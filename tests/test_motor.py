"""Testes do motor de conversão (sem interface)."""

import json
from pathlib import Path

import pytest

from conversor_markdown import motor
from conversor_markdown.motor import Config, Conversor, destino_livre, pasta_destino


# ------------------------------------------------------------------ nomes de saída
def test_destino_livre_usa_o_mesmo_nome(tmp_path):
    assert destino_livre(tmp_path / "dados.csv", tmp_path) == tmp_path / "dados.md"


def test_destino_livre_nunca_sobrescreve(tmp_path):
    (tmp_path / "dados.md").write_text("já existia")
    assert destino_livre(tmp_path / "dados.csv", tmp_path).name == "dados (csv).md"
    (tmp_path / "dados (csv).md").write_text("também")
    assert destino_livre(tmp_path / "dados.csv", tmp_path).name == "dados (csv) 2.md"


# ------------------------------------------------------------------ pasta de saída
def test_salva_ao_lado_do_original_por_padrao(tmp_path):
    arq = tmp_path / "sub" / "a.txt"
    assert pasta_destino(arq, Config(), raiz=None) == arq.parent


def test_pasta_de_saida_recria_subpastas(tmp_path):
    raiz, saida = tmp_path / "origem", tmp_path / "saida"
    cfg = Config(usar_pasta_saida=True, pasta_saida=str(saida))
    assert pasta_destino(raiz / "x" / "y" / "a.txt", cfg, raiz) == saida / "x" / "y"
    assert pasta_destino(raiz / "a.txt", cfg, raiz=None) == saida


# ------------------------------------------------------------------ configurações
@pytest.fixture
def config_temporaria(tmp_path, monkeypatch):
    monkeypatch.setattr(motor, "PASTA_CONFIG", tmp_path)
    monkeypatch.setattr(motor, "ARQ_CONFIG", tmp_path / "config.json")
    return tmp_path / "config.json"


def test_config_salva_e_carrega(config_temporaria):
    Config(tema="escuro", audio=True, pasta_saida="C:/saida").salvar()
    cfg = Config.carregar()
    assert (cfg.tema, cfg.audio, cfg.pasta_saida) == ("escuro", True, "C:/saida")


def test_config_padrao_segue_o_sistema_e_nao_envia_audio(config_temporaria):
    cfg = Config.carregar()            # arquivo ainda não existe
    assert cfg.tema == "sistema" and cfg.audio is False and cfg.ocr is True


def test_config_ignora_chaves_desconhecidas_e_arquivo_corrompido(config_temporaria):
    config_temporaria.write_text(json.dumps({"tema": "claro", "chave_antiga": 1}))
    assert Config.carregar().tema == "claro"
    config_temporaria.write_text("{ isto não é json")
    assert Config.carregar() == Config()


# ------------------------------------------------------------------ conversão
@pytest.fixture(scope="module")
def conversor():
    return Conversor()


def converter(conversor, arq: Path, **opcoes):
    return conversor.converter(arq, Config(**opcoes))


def test_csv_vira_tabela_com_acentos(conversor, tmp_path):
    arq = tmp_path / "dados.csv"
    arq.write_text("nome,cidade\nJoão,São Paulo\n", encoding="utf-8")
    r = converter(conversor, arq)
    assert r.ok and r.metodo == "MarkItDown"
    texto = r.destino.read_text(encoding="utf-8")
    assert "| nome | cidade |" in texto and "| João | São Paulo |" in texto


def test_html_mantem_titulo_negrito_e_link(conversor, tmp_path):
    arq = tmp_path / "pagina.html"
    arq.write_text('<h1>Título</h1><p><b>forte</b> e <a href="https://exemplo.com">link</a></p>', encoding="utf-8")
    texto = converter(conversor, arq).destino.read_text(encoding="utf-8")
    assert "# Título" in texto and "**forte**" in texto and "[link](https://exemplo.com)" in texto


def test_conversao_nao_apaga_md_existente(conversor, tmp_path):
    arq = tmp_path / "nota.txt"
    arq.write_text("novo", encoding="utf-8")
    (tmp_path / "nota.md").write_text("meu arquivo", encoding="utf-8")
    r = converter(conversor, arq)
    assert (tmp_path / "nota.md").read_text(encoding="utf-8") == "meu arquivo"
    assert r.destino.name == "nota (txt).md"


@pytest.mark.parametrize("nome", ["fala.wav", "fala.mp3", "video.mp4"])
def test_audio_com_transcricao_desligada_nao_sai_do_computador(conversor, tmp_path, monkeypatch, nome):
    def proibido(*_a, **_k):
        raise AssertionError("não deveria transcrever")
    monkeypatch.setattr(motor, "transcrever_audio", proibido)
    arq = tmp_path / nome
    arq.write_bytes(b"RIFF....WAVE")
    r = converter(conversor, arq, audio=False)
    assert not r.ok and r.ignorado and r.destino is None
    assert not list(tmp_path.glob("*.md"))


def test_imagem_com_ocr_desligado_e_ignorada(conversor, tmp_path):
    arq = tmp_path / "foto.png"
    arq.write_bytes(b"\x89PNG")
    r = converter(conversor, arq, ocr=False)
    assert r.ignorado == "OCR desligado" and not list(tmp_path.glob("*.md"))


def test_mp3_sem_ffmpeg_da_erro_claro(conversor, tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _nome: None)
    arq = tmp_path / "musica.mp3"
    arq.write_bytes(b"ID3")
    r = converter(conversor, arq, audio=True)
    assert not r.ok and "ffmpeg" in r.erro


@pytest.mark.windows_ocr
def test_ocr_le_texto_em_portugues(conversor, tmp_path):
    if not motor.ocr_disponivel("pt-BR"):
        pytest.skip("OCR do Windows em pt-BR não instalado")
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (900, 140), "white")
    ImageDraw.Draw(img).text((30, 40), "Coração e maçã: ação", fill="black",
                             font=ImageFont.truetype("arial.ttf", 48))
    arq = tmp_path / "texto.png"
    img.save(arq)
    r = converter(conversor, arq, ocr=True)
    assert r.ok and r.metodo == "OCR"
    assert "Coração e maçã" in r.destino.read_text(encoding="utf-8")
