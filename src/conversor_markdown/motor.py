"""Motor de conversão: MarkItDown + OCR nativo do Windows + transcrição de áudio.

Não depende da interface: a interface chama `Conversor.converter()` e recebe
o resultado de cada arquivo.
"""

import asyncio
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"}
EXT_AUDIO_NATIVO = {".wav", ".flac", ".aiff", ".aif"}   # sem precisar de ffmpeg
EXT_AUDIO_FFMPEG = {".mp3", ".m4a", ".ogg", ".wma", ".aac", ".mp4"}
EXT_AUDIO = EXT_AUDIO_NATIVO | EXT_AUDIO_FFMPEG

PASTA_CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "ConversorMarkdown"
ARQ_CONFIG = PASTA_CONFIG / "config.json"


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
        try:
            dados = json.loads(ARQ_CONFIG.read_text(encoding="utf-8"))
            campos = cls.__dataclass_fields__
            return cls(**{k: v for k, v in dados.items() if k in campos})
        except Exception:
            return cls()

    def salvar(self):
        try:
            PASTA_CONFIG.mkdir(parents=True, exist_ok=True)
            ARQ_CONFIG.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False),
                                  encoding="utf-8")
        except OSError:
            pass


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
def transcrever_audio(caminho: Path, idioma: str) -> str:
    import speech_recognition as sr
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
    with fonte as f:
        audio = rec.record(f)
    try:
        return rec.recognize_google(audio, language=idioma)
    except sr.UnknownValueError:
        return "(nenhuma fala reconhecida)"
    except sr.RequestError as e:
        raise RuntimeError(f"Sem acesso ao serviço de transcrição: {e}") from e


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
    def __init__(self):
        self._md = None

    def _markitdown(self):
        if self._md is None:
            from markitdown import MarkItDown
            self._md = MarkItDown(enable_plugins=False)
        return self._md

    def converter(self, arq: Path, cfg: Config, raiz: Path | None = None) -> Resultado:
        r = Resultado(origem=arq)
        try:
            ext = arq.suffix.lower()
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
                r.metodo = "MarkItDown"
            pasta = pasta_destino(arq, cfg, raiz)
            pasta.mkdir(parents=True, exist_ok=True)
            r.destino = destino_livre(arq, pasta)
            r.destino.write_text(conteudo, encoding="utf-8")
            r.ok = True
        except Exception as e:
            r.erro = f"{type(e).__name__}: {e}"
        return r
