"""Testes das correções da revisão de código (privacidade, travamentos, robustez)."""

import json
import queue
import threading
import time
import wave
import zipfile
from pathlib import Path

import pytest

from conversor_markdown import motor
from conversor_markdown.motor import Config, Conversor, gravar_sem_sobrescrever


def criar_wav(caminho: Path) -> Path:
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 800)
    return caminho


@pytest.fixture
def google_falso(monkeypatch):
    """Substitui o envio ao Google por um contador: nenhum teste acessa a internet."""
    import speech_recognition as sr
    chamadas = []

    def falso(self, audio, **kw):
        chamadas.append(getattr(self, "operation_timeout", None))
        return "texto falso"

    monkeypatch.setattr(sr.Recognizer, "recognize_google", falso)
    return chamadas


@pytest.fixture
def conversor():
    return Conversor()


# ---------------------------------------------------------------- privacidade (H1)
def test_audio_dentro_de_zip_nao_vai_ao_google_com_transcricao_desligada(conversor, tmp_path, google_falso):
    wav = criar_wav(tmp_path / "reuniao.wav")
    zip_ = tmp_path / "pacote.zip"
    with zipfile.ZipFile(zip_, "w") as z:
        z.write(wav, "reuniao.wav")
    conversor.converter(zip_, Config(audio=False))
    assert google_falso == []


def test_audio_com_extensao_trocada_nao_vai_ao_google(conversor, tmp_path, google_falso):
    dat = tmp_path / "gravacao.dat"
    dat.write_bytes(criar_wav(tmp_path / "x.wav").read_bytes())
    r = conversor.converter(dat, Config(audio=False))
    assert google_falso == []
    assert not r.ok


def test_arquivo_binario_com_extensao_txt_da_erro_em_vez_de_lixo(conversor, tmp_path, google_falso):
    txt = tmp_path / "falso.txt"
    txt.write_bytes(criar_wav(tmp_path / "y.wav").read_bytes())
    r = conversor.converter(txt, Config(audio=False))
    assert not r.ok and "não é texto" in r.erro
    assert not list(tmp_path.glob("*.md"))


def test_envio_ao_google_fora_da_transcricao_e_bloqueado(google_falso):
    import speech_recognition as sr
    motor.travar_envio_de_audio()
    with pytest.raises(motor.EnvioBloqueado):
        sr.Recognizer().recognize_google(None)
    assert google_falso == []


def test_transcricao_ligada_envia_com_limite_de_tempo(tmp_path, google_falso):
    texto = motor.transcrever_audio(criar_wav(tmp_path / "fala.wav"), "pt-BR")
    assert texto == "texto falso"
    assert google_falso == [motor.TEMPO_LIMITE_REDE]


# ---------------------------------------------------------------- configuração (M3)
@pytest.fixture
def config_temporaria(tmp_path, monkeypatch):
    monkeypatch.setattr(motor, "PASTA_CONFIG", tmp_path)
    monkeypatch.setattr(motor, "ARQ_CONFIG", tmp_path / "config.json")
    return tmp_path / "config.json"


def test_config_com_tipos_errados_volta_ao_padrao(config_temporaria):
    config_temporaria.write_text(json.dumps({
        "geometria": 123, "pasta_saida": None, "tema": "roxo", "ocr": "sim", "audio": 1,
        "idioma": "en-US",
    }), encoding="utf-8")
    cfg = Config.carregar()
    padrao = Config()
    assert (cfg.geometria, cfg.pasta_saida, cfg.tema, cfg.ocr, cfg.audio) == (
        padrao.geometria, padrao.pasta_saida, padrao.tema, padrao.ocr, padrao.audio)
    assert cfg.idioma == "en-US"                    # campo válido é mantido


def test_config_que_nao_e_objeto_volta_ao_padrao(config_temporaria):
    config_temporaria.write_text("[1, 2, 3]", encoding="utf-8")
    assert Config.carregar() == Config()


def test_salvar_config_nao_deixa_arquivo_temporario(config_temporaria):
    assert Config(idioma="en-US").salvar()
    assert Config.carregar().idioma == "en-US"
    assert not list(config_temporaria.parent.glob("*.tmp"))


# ---------------------------------------------------------------- gravação (M4) e tamanho (M5)
def test_gravacao_nunca_sobrescreve_e_nao_deixa_temporario(tmp_path):
    original = tmp_path / "relatório de ação.md"
    original.write_text("não mexa", encoding="utf-8")
    destino = gravar_sem_sobrescrever(tmp_path / "relatório de ação.pdf", tmp_path, "# novo")
    assert original.read_text(encoding="utf-8") == "não mexa"
    assert destino.name == "relatório de ação (pdf).md"
    assert destino.read_text(encoding="utf-8") == "# novo"
    assert not list(tmp_path.glob("*.tmp"))


def test_caminho_com_acentos_converte(conversor, tmp_path):
    pasta = tmp_path / "Ações e Relatórios"
    pasta.mkdir()
    arq = pasta / "maçã.csv"
    arq.write_text("Fruta,Preço\nMaçã,2,50\n", encoding="utf-8")
    r = conversor.converter(arq, Config())
    assert r.ok, r.erro
    assert "Maçã" in r.destino.read_text(encoding="utf-8")


def test_arquivo_grande_demais_da_erro_claro(conversor, tmp_path, monkeypatch):
    monkeypatch.setattr(motor, "LIMITE_ARQUIVO", 10)
    arq = tmp_path / "grande.txt"
    arq.write_text("x" * 100, encoding="utf-8")
    r = conversor.converter(arq, Config())
    assert not r.ok and "grande demais" in r.erro


# ---------------------------------------------------------------- janela
def test_listar_arquivos_ignora_lixo_do_sistema_e_pasta_de_saida(tmp_path):
    from conversor_markdown.app import listar_arquivos
    for nome in ("bom.pdf", "desktop.ini", "Thumbs.db", "~$rascunho.docx", ".oculto.txt", "velho.md"):
        (tmp_path / nome).write_text("x", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "outro.txt").write_text("x", encoding="utf-8")
    (tmp_path / "saida").mkdir()
    (tmp_path / "saida" / "gerado.txt").write_text("x", encoding="utf-8")
    nomes = [p.name for p in listar_arquivos(tmp_path, tmp_path / "saida")]
    assert nomes == ["bom.pdf", "outro.txt"]


def test_previa_le_so_o_comeco_de_arquivos_grandes(tmp_path):
    from conversor_markdown.app import LIMITE_PREVIA, ler_previa
    md = tmp_path / "enorme.md"
    md.write_text("a" * (LIMITE_PREVIA * 3), encoding="utf-8")
    texto, cortado = ler_previa(md)
    assert cortado and len(texto) == LIMITE_PREVIA


def test_realce_da_previa_nao_trava_com_linha_patologica():
    from conversor_markdown.app import RE_REALCE
    inicio = time.perf_counter()
    list(RE_REALCE.finditer("[" * 200_000 + "x"))
    list(RE_REALCE.finditer("**" * 100_000))
    assert time.perf_counter() - inicio < 2


class _AppFalso:
    """O mínimo que `App._trabalhar` usa, sem abrir janela."""

    def __init__(self, conversor):
        self.cancelar = threading.Event()
        self.fila = queue.Queue()
        self.conversor = conversor

    def mensagens(self):
        out = []
        while not self.fila.empty():
            out.append(self.fila.get_nowait())
        return out


def test_cancelar_devolve_os_restantes_para_a_fila():
    from conversor_markdown.app import App

    class ConversorQueCancela:
        def converter(self, arq, cfg, raiz, cancelar=None):
            falso.cancelar.set()                    # o usuário clica em Cancelar durante o 1º arquivo
            return motor.Resultado(origem=arq, ok=True, destino=arq)

    falso = _AppFalso(ConversorQueCancela())
    lote = [(f"i{n}", Path(f"{n}.txt"), None) for n in range(3)]
    App._trabalhar(falso, lote, Config())
    tipos = [m[0] for m in falso.mensagens()]
    assert tipos == ["andamento", "resultado", "cancelados", "fim"]


def test_falha_inesperada_nao_deixa_a_janela_presa_em_convertendo():
    from conversor_markdown.app import App

    class ConversorQuebrado:
        def converter(self, arq, cfg, raiz, cancelar=None):
            raise SystemError("falha interna")

    falso = _AppFalso(ConversorQuebrado())
    App._trabalhar(falso, [("i0", Path("a.txt"), None)], Config())
    msgs = falso.mensagens()
    assert msgs[-1][0] == "fim"
    assert "falha interna" in msgs[1][2].erro


def test_realce_continua_marcando_negrito_e_links_comuns():
    from conversor_markdown.app import RE_REALCE
    achados = [m.group(0) for m in RE_REALCE.finditer(
        'Veja **muito importante** e **a *b* c** no [site](https://exemplo.com/a b "título").')]
    assert achados == ["**muito importante**", "**a *b* c**", '[site](https://exemplo.com/a b "título")']


def test_gravacao_que_falha_nao_deixa_temporario(tmp_path, monkeypatch):
    def falha(self, *a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(Path, "write_text", falha)
    with pytest.raises(OSError):
        gravar_sem_sobrescrever(tmp_path / "a.pdf", tmp_path, "texto")
    monkeypatch.undo()
    assert not list(tmp_path.iterdir())
