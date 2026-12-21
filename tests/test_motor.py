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


def _pdf_digitalizado(caminho: Path, texto: str) -> Path:
    """PDF só de imagem (sem texto selecionável), como uma folha escaneada."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1700, 2200), "white")
    ImageDraw.Draw(img).text((120, 300), texto, fill="black", font=ImageFont.truetype("arial.ttf", 72))
    img.save(caminho, "PDF", resolution=200)
    return caminho


def test_pdf_digitalizado_com_ocr_desligado_da_erro_claro(conversor, tmp_path):
    arq = _pdf_digitalizado(tmp_path / "prova.pdf", "Questão 1")
    r = converter(conversor, arq, ocr=False)
    assert not r.ok and "digitalizado" in r.erro and "OCR" in r.erro
    assert not list(tmp_path.glob("*.md"))           # nada de .md vazio marcado como convertido


def test_ocr_de_pdf_para_quando_cancelado(tmp_path):
    import threading
    arq = _pdf_digitalizado(tmp_path / "longo.pdf", "Página")
    cancelar = threading.Event()
    cancelar.set()
    with pytest.raises(motor.Cancelado):
        motor.ocr_pdf(arq, "pt-BR", [0], cancelar)


def test_linhas_na_mesma_altura_viram_uma_so():
    C = motor.Caixa
    caixas = [
        C(100, 100, 900, 130, "Questão 1 – Base e coordenadas"), C(1400, 98, 1600, 128, "2,0 pontos"),
        C(700, 200, 720, 225, "2"), C(600, 202, 620, 227, "1"),        # linha de uma matriz, fora de ordem
        C(600, 240, 620, 265, "3"), C(700, 238, 720, 263, "6"),
    ]
    assert motor.juntar_na_mesma_altura(caixas, 1700) == [
        "Questão 1 – Base e coordenadas 2,0 pontos", "1 2", "3 6"]


def test_duas_colunas_de_texto_nao_se_misturam():
    C = motor.Caixa
    caixas = [C(50, 100, 800, 130, "fim da frase da coluna esquerda"),
              C(900, 102, 1650, 132, "começo da frase da coluna direita")]
    assert motor.juntar_na_mesma_altura(caixas, 1700) == [
        "fim da frase da coluna esquerda", "começo da frase da coluna direita"]


def test_colchete_alto_nao_junta_as_linhas_da_matriz():
    C = motor.Caixa
    caixas = [C(580, 190, 595, 280, "["),                          # colchete que cobre as 2 linhas
              C(600, 200, 620, 225, "1"), C(700, 200, 720, 225, "2"),
              C(600, 240, 620, 265, "3"), C(700, 240, 720, 265, "6")]
    linhas = motor.juntar_na_mesma_altura(caixas, 1700)
    assert "1 2" in linhas and "3 6" in linhas


def test_fim_de_paragrafo_nao_se_junta_com_a_outra_coluna():
    C = motor.Caixa
    caixas = [C(50, 60, 800, 90, "linha inteira da coluna esquerda"),
              C(900, 60, 1650, 90, "linha inteira da coluna direita"),
              C(50, 100, 250, 130, "do tema."),                     # fim curto do parágrafo
              C(900, 102, 1650, 132, "outra frase da coluna direita")]
    assert motor.juntar_na_mesma_altura(caixas, 1700) == [
        "linha inteira da coluna esquerda", "linha inteira da coluna direita",
        "do tema.", "outra frase da coluna direita"]


def test_tres_colunas_estreitas_de_texto_nao_se_misturam():
    C = motor.Caixa
    caixas = []
    for linha in range(3):
        y = 100 + 40 * linha
        for col, x in enumerate((50, 600, 1150)):
            caixas.append(C(x, y, x + 450, y + 30, f"c{col}l{linha}"))   # 450 px < 30% de 1700
    assert motor.juntar_na_mesma_altura(caixas, 1700) == [f"c{c}l{l}" for l in range(3) for c in range(3)]


def test_caixa_sem_altura_fica_sozinha():
    C = motor.Caixa
    caixas = [C(100, 100, 300, 130, "título"), C(400, 110, 500, 110, "_")]
    assert motor.juntar_na_mesma_altura(caixas, 1700) == ["título", "_"]


def test_numero_de_pagina_sozinho_nao_conta_como_texto():
    assert motor._parece_sem_texto("  12 \n")
    assert motor._parece_sem_texto("Pág. 3/4")
    assert not motor._parece_sem_texto("Questão 1 – Matrizes e operações")


def test_pdf_misto_mantem_texto_e_acrescenta_paginas_lidas():
    md = motor._montar_pdf_com_ocr("Texto digitado\n", 3, {1: "Folha escaneada", 2: ""})
    assert md.startswith("Texto digitado\n\n## Páginas digitalizadas")
    assert "### Página 2\n\nFolha escaneada" in md and "Página 3" not in md


def test_pdf_todo_digitalizado_tem_uma_secao_por_pagina():
    md = motor._montar_pdf_com_ocr("", 2, {0: "Primeira", 1: ""})
    assert md == "## Página 1\n\nPrimeira\n\n## Página 2\n\n*(nenhum texto encontrado nesta página)*\n"


@pytest.mark.windows_ocr
def test_pdf_digitalizado_passa_pelo_ocr(conversor, tmp_path):
    if not motor.ocr_disponivel("pt-BR"):
        pytest.skip("OCR do Windows em pt-BR não instalado")
    arq = _pdf_digitalizado(tmp_path / "prova.pdf", "Álgebra Linear: avaliação")
    r = converter(conversor, arq, ocr=True)
    assert r.ok and r.metodo == "OCR"
    texto = r.destino.read_text(encoding="utf-8")
    assert texto.startswith("## Página 1\n") and "Álgebra Linear" in texto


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
