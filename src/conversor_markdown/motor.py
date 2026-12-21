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
    return "\n".join(_ocr_linhas(caminho, idioma))


DPI_PAGINA_PDF = 300          # resolução usada para desenhar uma página de PDF antes do OCR
LADO_MAXIMO_OCR = 5000        # o OCR do Windows aceita até ~10000 px; 5000 limita a memória


def _ocr_linhas(caminho: Path, idioma: str) -> list[str]:
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage import FileAccessMode, StorageFile

    async def _ocr():
        arq = await StorageFile.get_file_from_path_async(str(caminho.resolve()))
        stream = await arq.open_async(FileAccessMode.READ)
        try:                                   # fechar o arquivo: no Windows, aberto ele não pode ser apagado
            decoder = await BitmapDecoder.create_async(stream)
            bmp = await decoder.get_software_bitmap_async()
        finally:
            stream.close()
        motor = (OcrEngine.try_create_from_language(Language(idioma))
                 or OcrEngine.try_create_from_user_profile_languages())
        if motor is None:
            raise RuntimeError(f"OCR do Windows sem suporte ao idioma {idioma}")
        largura = bmp.pixel_width                  # ler antes de fechar: depois de close() vale 0
        try:
            res = await motor.recognize_async(bmp)
        finally:
            bmp.close()                            # até ~100 MB por página de PDF: não esperar o coletor
        caixas = []
        for linha in res.lines:
            palavras = [p.bounding_rect for p in linha.words]
            if palavras and linha.text.strip():
                caixas.append(Caixa(min(r.x for r in palavras), min(r.y for r in palavras),
                                    max(r.x + r.width for r in palavras),
                                    max(r.y + r.height for r in palavras), linha.text))
        return juntar_na_mesma_altura(caixas, largura)

    return asyncio.run(_ocr())


@dataclass(frozen=True)
class Caixa:
    """Uma linha reconhecida pelo OCR e o retângulo que ela ocupa na imagem (em pixels)."""
    x0: float
    y0: float
    x1: float
    y1: float
    texto: str


SOBREPOSICAO_MINIMA = 0.5     # fração da altura que precisa coincidir para estar "na mesma altura"
FRACAO_ESTREITA = 0.3         # mais estreita que isso (da largura da imagem): título curto, pontuação, número
ALTURA_MAXIMA = 2.0           # caixas mais altas que isso (× altura mediana), como colchetes, ficam sozinhas
ALTURA_MINIMA = 0.3           # traços e pontos pequenos não baixam a régua abaixo disso (× altura mediana)
LARGURA_DE_TEXTO = 6.0        # linha com texto corrido: pelo menos isso de largura (× altura mediana)
GRUPOS_RECENTES = 8           # quantos grupos acima ainda podem receber uma linha


def juntar_na_mesma_altura(caixas: list[Caixa], largura: float) -> list[str]:
    """O OCR do Windows devolve como linhas separadas o que está lado a lado na folha: o título da
    questão e a pontuação, os números de cada linha de uma matriz. Aqui elas viram uma linha só,
    da esquerda para a direita.

    Para não estragar outros documentos:
    - duas linhas largas nunca se juntam (são duas colunas de texto);
    - uma linha alinhada à esquerda com uma linha de texto logo acima ou abaixo faz parte de uma
      coluna de texto; se todos os pedaços da mesma altura são de colunas (o fim de um parágrafo e a
      linha da coluna vizinha, ou colunas estreitas de jornal), eles não se juntam. A pontuação da
      questão e os números de uma matriz não ficam alinhados com texto, então juntam;
    - a linha é comparada com a primeira do grupo, para não ir encadeando linhas cada vez mais baixas;
    - caixas muito altas (um colchete de matriz) ou sem altura ficam sozinhas."""
    if not caixas:
        return []
    alturas = sorted(c.y1 - c.y0 for c in caixas)
    mediana = max(alturas[len(alturas) // 2], 1.0)
    estreito = FRACAO_ESTREITA * max(largura, 1)
    ordenadas = sorted(caixas, key=lambda c: (c.y0, c.x0))

    def larga(c: Caixa) -> bool:
        return c.x1 - c.x0 >= estreito

    def sozinha(c: Caixa) -> bool:
        altura = c.y1 - c.y0
        return altura <= 0 or altura > ALTURA_MAXIMA * mediana

    em_coluna: dict[int, bool] = {}

    def faz_parte_de_coluna(c: Caixa) -> bool:
        if id(c) not in em_coluna:
            em_coluna[id(c)] = any(
                o is not c and o.x1 - o.x0 >= LARGURA_DE_TEXTO * mediana
                and abs(o.x0 - c.x0) <= mediana
                and max(o.y0 - c.y1, c.y0 - o.y1) <= 1.5 * mediana
                for o in ordenadas)
        return em_coluna[id(c)]

    def pode_juntar(c: Caixa, grupo: list[Caixa]) -> bool:
        if larga(c) and any(larga(m) for m in grupo):
            return False
        # Se todos os pedaços pertencem a colunas de texto, são colunas lado a lado (o fim de um
        # parágrafo e a linha da coluna vizinha). Basta um pedaço solto, como a pontuação da questão
        # ou um número de matriz, para ser uma linha só da folha.
        return not all(faz_parte_de_coluna(x) for x in (c, *grupo))

    grupos: list[list[Caixa]] = []
    for c in ordenadas:
        melhor, melhor_sobra = None, 0.0
        if not sozinha(c):
            altura = c.y1 - c.y0
            for grupo in grupos[-GRUPOS_RECENTES:]:
                ancora = grupo[0]
                if sozinha(ancora):
                    continue
                regua = SOBREPOSICAO_MINIMA * max(min(altura, ancora.y1 - ancora.y0), ALTURA_MINIMA * mediana)
                sobra = min(c.y1, ancora.y1) - max(c.y0, ancora.y0)
                if sobra >= regua and sobra > melhor_sobra and pode_juntar(c, grupo):
                    melhor, melhor_sobra = grupo, sobra
        if melhor is None:
            grupos.append([c])
        else:
            melhor.append(c)
    grupos.sort(key=lambda g: min(m.y0 for m in g))
    return [" ".join(i.texto for i in sorted(g, key=lambda i: i.x0)) for g in grupos]


class Cancelado(RuntimeError):
    """O usuário pediu para parar no meio do OCR de um PDF."""


MINIMO_DE_CARACTERES = 10     # menos letras/dígitos que isso: página escaneada com número de página ou carimbo


def _parece_sem_texto(texto: str) -> bool:
    """Uma folha escaneada às vezes traz um número de página ou carimbo selecionável;
    isso não conta como texto da página."""
    return sum(c.isalnum() for c in texto) < MINIMO_DE_CARACTERES


def paginas_sem_texto(caminho: Path) -> tuple[int, list[int]]:
    """Total de páginas do PDF e os índices (a partir de 0) das que não têm texto selecionável."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(caminho))
    try:
        vazias = []
        for i in range(len(doc)):
            pagina = doc[i]
            try:
                texto = pagina.get_textpage()
                try:
                    if _parece_sem_texto(texto.get_text_range()):
                        vazias.append(i)
                finally:
                    texto.close()
            finally:
                pagina.close()
        return len(doc), vazias
    finally:
        doc.close()


def ocr_pdf(caminho: Path, idioma: str, paginas: list[int],
            cancelar: threading.Event | None = None) -> dict[int, str]:
    """Desenha as páginas indicadas a ~300 dpi e passa cada uma pelo OCR do Windows.
    Devolve o texto de cada página, uma linha reconhecida por parágrafo.
    Confere `cancelar` antes de cada página: um PDF de muitas páginas leva minutos."""
    import tempfile

    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(caminho))
    textos: dict[int, str] = {}
    try:
        with tempfile.TemporaryDirectory(prefix="conversor-ocr-", ignore_cleanup_errors=True) as tmp:
            for i in paginas:
                if cancelar is not None and cancelar.is_set():
                    raise Cancelado("conversão cancelada")
                pagina = doc[i]
                try:
                    largura, altura = pagina.get_size()        # em pontos (72 por polegada)
                    escala = min(DPI_PAGINA_PDF / 72, LADO_MAXIMO_OCR / max(largura, altura, 1))
                    bitmap = pagina.render(scale=escala, grayscale=True)   # cinza: 1/4 da memória
                    try:
                        png = Path(tmp) / f"pagina-{i + 1}.png"
                        with bitmap.to_pil() as imagem:
                            imagem.save(png)
                    finally:
                        bitmap.close()
                finally:
                    pagina.close()
                textos[i] = "\n\n".join(_ocr_linhas(png, idioma))
                png.unlink(missing_ok=True)
    finally:
        doc.close()
    return textos


def _montar_pdf_com_ocr(texto_markitdown: str, total: int, lidas: dict[int, str]) -> str:
    """Junta o texto do MarkItDown com o das páginas lidas por OCR.
    PDF todo digitalizado: uma seção por página. PDF misto: o texto do MarkItDown e, depois,
    as páginas digitalizadas, cada uma com o seu número."""
    vazio = "*(nenhum texto encontrado nesta página)*"
    if not texto_markitdown.strip():
        return "\n\n".join(f"## Página {i + 1}\n\n{lidas.get(i) or vazio}" for i in range(total)) + "\n"
    extras = "\n\n".join(f"### Página {i + 1}\n\n{t}" for i, t in sorted(lidas.items()) if t.strip())
    if not extras:
        return texto_markitdown
    return f"{texto_markitdown.rstrip()}\n\n## Páginas digitalizadas (lidas por OCR)\n\n{extras}\n"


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

    @staticmethod
    def _ocr_do_pdf(arq: Path, conteudo: str, cfg: Config, r: Resultado,
                    cancelar: threading.Event | None = None) -> str:
        """Páginas sem texto selecionável (digitalizadas ou fotos) passam pelo OCR do Windows.
        Sem isso, um PDF escaneado virava um .md vazio marcado como convertido.

        Se o MarkItDown já achou texto, uma falha do OCR (PDF com senha, arquivo que o pdfium
        recusa) não estraga a conversão: fica o texto do MarkItDown."""
        tudo_vazio = not conteudo.strip()
        if not cfg.ocr:
            if tudo_vazio:
                raise RuntimeError("o PDF não tem texto selecionável (parece digitalizado). "
                                   "Ligue \"Ler texto de imagens (OCR)\" para ler as páginas.")
            return conteudo
        try:
            total, vazias = paginas_sem_texto(arq)
            if tudo_vazio and not vazias:
                # O pdfium vê texto que o MarkItDown (pdfminer) não conseguiu ler, por exemplo uma
                # fonte sem tabela de caracteres: lê todas as páginas pelo OCR.
                vazias = list(range(total))
            if not vazias:
                return conteudo
            lidas = ocr_pdf(arq, cfg.idioma, vazias, cancelar)
        except Cancelado:
            raise
        except Exception as e:
            if not tudo_vazio:
                return conteudo
            raise RuntimeError(f"o PDF não tem texto selecionável e o OCR falhou: {e}") from e
        if tudo_vazio and not any(t.strip() for t in lidas.values()):
            raise RuntimeError("o PDF não tem texto selecionável e o OCR não encontrou texto nas páginas")
        r.metodo = "OCR" if tudo_vazio else "MarkItDown + OCR"
        return _montar_pdf_com_ocr(conteudo, total, lidas)

    def converter(self, arq: Path, cfg: Config, raiz: Path | None = None,
                  cancelar: threading.Event | None = None) -> Resultado:
        """`cancelar`: se for ligado no meio de um PDF digitalizado, o OCR para na próxima página."""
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
                if ext == ".pdf":
                    conteudo = self._ocr_do_pdf(arq, conteudo, cfg, r, cancelar)
            pasta = pasta_destino(arq, cfg, raiz)
            pasta.mkdir(parents=True, exist_ok=True)
            r.destino = gravar_sem_sobrescrever(arq, pasta, conteudo)
            r.ok = True
        except EnvioBloqueado as e:
            r.erro = f"Bloqueado por privacidade: {e}"
        except Exception as e:           # MemoryError também: um arquivo ruim não derruba o lote
            r.erro = f"{type(e).__name__}: {e}"
        return r
