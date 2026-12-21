"""Motor de conversão: MarkItDown + OCR nativo do Windows + transcrição de áudio.

Não depende da interface: a interface chama `Conversor.converter()` e recebe
o resultado de cada arquivo.
"""

import asyncio
import json
import os
import threading
from dataclasses import asdict, dataclass, fields
from pathlib import Path

EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"}
EXT_AUDIO_NATIVO = {".wav", ".flac", ".aiff", ".aif"}   # sem precisar de ffmpeg
EXT_AUDIO_FFMPEG = {".mp3", ".m4a", ".ogg", ".wma", ".aac", ".mp4"}
EXT_AUDIO = EXT_AUDIO_NATIVO | EXT_AUDIO_FFMPEG

PASTA_CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "ConversorMarkdown"
ARQ_CONFIG = PASTA_CONFIG / "config.json"

MB = 1024 * 1024
LIMITE_ARQUIVO = 300 * MB      # acima disso o MarkItDown pode esgotar a memória
LIMITE_AUDIO = 25 * MB         # o serviço de transcrição recusa áudios longos
TEMPO_LIMITE_REDE = 60         # segundos de espera pelo serviço de transcrição
TEMAS_VALIDOS = {"sistema", "claro", "escuro"}


# ---------------------------------------------------------------- configurações
@dataclass
class Config:
    tema: str = "sistema"               # "sistema" (segue o Windows), "claro" ou "escuro"
    usar_pasta_saida: bool = False      # False = salva ao lado do original
    pasta_saida: str = ""
    ocr: bool = True
    audio: bool = False                 # envia o áudio ao Google: desligado por padrão
    idioma: str = "pt-BR"
    geometria: str = "1000x640"
    ultima_pasta: str = ""              # onde os diálogos de escolha abrem

    @classmethod
    def carregar(cls) -> "Config":
        """Lê o config.json. Campo ausente, desconhecido ou com tipo errado volta ao padrão,
        para que um arquivo estragado nunca impeça o programa de abrir."""
        try:
            dados = json.loads(ARQ_CONFIG.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(dados, dict):
            return cls()
        padrao = cls()
        valores = {}
        for campo in fields(cls):
            v = dados.get(campo.name)
            if type(v) is type(getattr(padrao, campo.name)):   # bool não passa por str e vice-versa
                valores[campo.name] = v
        cfg = cls(**valores)
        if cfg.tema not in TEMAS_VALIDOS:
            cfg.tema = padrao.tema
        return cfg

    def salvar(self) -> bool:
        """Grava de forma atômica (arquivo temporário + troca), para nunca deixar o config pela metade."""
        tmp = ARQ_CONFIG.with_suffix(".tmp")
        try:
            PASTA_CONFIG.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, ARQ_CONFIG)
            return True
        except OSError:
            return False


# ---------------------------------------------------------------- destino
def destino_livre(arq: Path, pasta: Path) -> Path:
    """Escolhe um nome .md que ainda não exista em `pasta`, para nunca sobrescrever."""
    destino = pasta / f"{arq.stem}.md"
    if not destino.exists():
        return destino
    ext = arq.suffix.lstrip(".") or "arquivo"
    destino = pasta / f"{arq.stem} ({ext}).md"
    n = 2
    while destino.exists():
        destino = pasta / f"{arq.stem} ({ext}) {n}.md"
        n += 1
    return destino


def gravar_sem_sobrescrever(arq: Path, pasta: Path, conteudo: str) -> Path:
    """Grava o .md num nome livre sem nunca sobrescrever, nem deixar arquivo pela metade.

    O texto vai primeiro para um arquivo temporário e só depois ganha o nome final. No
    Windows, `os.rename` falha se o destino já existir; então, se outro processo criar o
    mesmo nome no meio do caminho, tentamos o próximo nome livre.
    """
    tmp = pasta / f".{arq.stem}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        tmp.write_text(conteudo, encoding="utf-8")    # dentro do try: se falhar, o finally apaga o .tmp
        for _ in range(1000):
            destino = destino_livre(arq, pasta)
            try:
                os.rename(tmp, destino)
                return destino
            except FileExistsError:
                continue
        raise RuntimeError("Não foi possível encontrar um nome livre para o .md")
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def pasta_destino(arq: Path, cfg: Config, raiz: Path | None) -> Path:
    """Ao lado do original, ou na pasta de saída (mantendo subpastas se veio de uma pasta)."""
    if not (cfg.usar_pasta_saida and cfg.pasta_saida):
        return arq.parent
    base = Path(cfg.pasta_saida)
    if raiz is not None:
        try:
            return base / arq.parent.relative_to(raiz)
        except ValueError:
            pass
    return base


# ---------------------------------------------------------------- OCR
def ocr_disponivel(idioma: str) -> bool:
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine
        return OcrEngine.try_create_from_language(Language(idioma)) is not None
    except Exception:
        return False


def ocr_imagem(caminho: Path, idioma: str) -> str:
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage import FileAccessMode, StorageFile

    async def _ocr():
        arq = await StorageFile.get_file_from_path_async(str(caminho.resolve()))
        stream = await arq.open_async(FileAccessMode.READ)
        decoder = await BitmapDecoder.create_async(stream)
        bmp = await decoder.get_software_bitmap_async()
        motor = (OcrEngine.try_create_from_language(Language(idioma))
                 or OcrEngine.try_create_from_user_profile_languages())
        if motor is None:
            raise RuntimeError(f"OCR do Windows sem suporte ao idioma {idioma}")
        res = await motor.recognize_async(bmp)
        return "\n".join(linha.text for linha in res.lines)

    return asyncio.run(_ocr())


# ---------------------------------------------------------------- áudio
# Trava de privacidade: o único lugar que pode chamar o Google é `transcrever_audio`, e só
# quando o usuário ligou a opção. Qualquer outra chamada (por exemplo, de dentro do
# MarkItDown, para um áudio escondido num .zip ou com a extensão trocada) é bloqueada.
_permissao = threading.local()


class EnvioBloqueado(RuntimeError):
    """Algo tentou enviar áudio ao Google sem a opção "Transcrever áudio" ligada."""


def travar_envio_de_audio() -> None:
    """Substitui `Recognizer.recognize_google` por uma versão que só funciona com permissão."""
    try:
        import speech_recognition as sr
    except ImportError:
        return
    original = sr.Recognizer.recognize_google
    if getattr(original, "_travado", False):
        return

    def recognize_google_travado(self, *args, **kwargs):
        if not getattr(_permissao, "audio", False):
            raise EnvioBloqueado("envio de áudio ao Google bloqueado: a transcrição está desligada")
        return original(self, *args, **kwargs)

    recognize_google_travado._travado = True
    sr.Recognizer.recognize_google = recognize_google_travado


def transcrever_audio(caminho: Path, idioma: str) -> str:
    import speech_recognition as sr
    travar_envio_de_audio()
    if caminho.stat().st_size > LIMITE_AUDIO:
        raise RuntimeError(f"Áudio grande demais para transcrever (limite de {LIMITE_AUDIO // MB} MB). "
                           "Corte o áudio em partes menores.")
    ext = caminho.suffix.lower()
    if ext in EXT_AUDIO_FFMPEG:
        import shutil
        if not shutil.which("ffmpeg"):
            raise RuntimeError(f"Arquivos {ext} precisam do ffmpeg instalado; "
                               "converta para .wav ou instale o ffmpeg.")
        import io

        from pydub import AudioSegment
        buf = io.BytesIO()
        AudioSegment.from_file(str(caminho)).export(buf, format="wav")
        buf.seek(0)
        fonte = sr.AudioFile(buf)
    else:
        fonte = sr.AudioFile(str(caminho))
    rec = sr.Recognizer()
    rec.operation_timeout = TEMPO_LIMITE_REDE      # sem isso, uma rede travada prende a conversão
    with fonte as f:
        audio = rec.record(f)
    _permissao.audio = True
    try:
        return rec.recognize_google(audio, language=idioma)
    except sr.UnknownValueError:
        return "(nenhuma fala reconhecida)"
    except sr.RequestError as e:
        raise RuntimeError(f"Sem acesso ao serviço de transcrição: {e}") from e
    except TimeoutError as e:
        raise RuntimeError(f"O serviço de transcrição não respondeu em {TEMPO_LIMITE_REDE} s.") from e
    finally:
        _permissao.audio = False


def parece_binario(texto: str) -> bool:
    """True se o texto tem cara de bytes binários (ex.: um .wav renomeado para .txt)."""
    amostra = texto[:8192]
    if not amostra:
        return False
    if "\x00" in amostra:
        return True
    controles = sum(1 for c in amostra if ord(c) < 32 and c not in "\t\n\r\f")
    return controles / len(amostra) > 0.10


# ---------------------------------------------------------------- conversor
@dataclass
class Resultado:
    origem: Path
    destino: Path | None = None
    ok: bool = False
    erro: str = ""
    metodo: str = ""          # "MarkItDown", "OCR", "Transcrição"
    ignorado: str = ""        # motivo, quando o arquivo foi pulado de propósito


class Conversor:
    def __init__(self) -> None:
        self._md = None
        self._trava = threading.Lock()

    def _markitdown(self):
        """MarkItDown sem o conversor de áudio dele: áudio só é transcrito por `transcrever_audio`,
        que respeita a opção do usuário. Sem isso, um áudio dentro de um .zip, ou com a extensão
        trocada, seria enviado ao Google mesmo com a transcrição desligada."""
        with self._trava:
            if self._md is None:
                from markitdown import MarkItDown
                from markitdown.converters import AudioConverter
                md = MarkItDown(enable_plugins=False)
                md._converters[:] = [r for r in md._converters if not isinstance(r.converter, AudioConverter)]
                self._md = md
            return self._md

    def converter(self, arq: Path, cfg: Config, raiz: Path | None = None) -> Resultado:
        r = Resultado(origem=arq)
        travar_envio_de_audio()
        try:
            ext = arq.suffix.lower()
            tamanho = arq.stat().st_size
            if tamanho > LIMITE_ARQUIVO:
                raise RuntimeError(f"arquivo grande demais ({tamanho // MB} MB; o limite é {LIMITE_ARQUIVO // MB} MB)")
            # Sem isso o MarkItDown transcreveria o áudio (enviando-o ao Google) mesmo
            # com a opção desligada, e geraria .md vazios para imagens.
            if ext in EXT_AUDIO and not cfg.audio:
                r.ignorado = "transcrição de áudio desligada"
                return r
            if ext in EXT_IMAGEM and not cfg.ocr:
                r.ignorado = "OCR desligado"
                return r
            if ext in EXT_IMAGEM:
                texto = ocr_imagem(arq, cfg.idioma).strip()
                conteudo = f"# {arq.name}\n\n{texto or '(nenhum texto encontrado na imagem)'}\n"
                r.metodo = "OCR"
            elif ext in EXT_AUDIO:
                texto = transcrever_audio(arq, cfg.idioma).strip()
                conteudo = f"# {arq.name}\n\n{texto}\n"
                r.metodo = "Transcrição"
            else:
                conteudo = self._markitdown().convert(str(arq)).text_content
                if parece_binario(conteudo):
                    raise RuntimeError("o conteúdo não é texto (o arquivo parece ser de outro tipo "
                                       "que a extensão indica)")
                r.metodo = "MarkItDown"
            pasta = pasta_destino(arq, cfg, raiz)
            pasta.mkdir(parents=True, exist_ok=True)
            r.destino = gravar_sem_sobrescrever(arq, pasta, conteudo)
            r.ok = True
        except EnvioBloqueado as e:
            r.erro = f"Bloqueado por privacidade: {e}"
        except Exception as e:           # MemoryError também: um arquivo ruim não derruba o lote
            r.erro = f"{type(e).__name__}: {e}"
        return r
