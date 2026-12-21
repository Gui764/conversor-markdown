"""Testes das funções da interface que não precisam abrir a janela."""

from pathlib import Path

from conversor_markdown import __version__
from conversor_markdown.app import pasta_inicial, recurso


def test_versao_no_formato_semver():
    assert len(__version__.split(".")) == 3 and all(p.isdigit() for p in __version__.split("."))


def test_dialogos_nunca_abrem_na_pasta_de_onde_o_exe_foi_iniciado(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    inicial = Path(pasta_inicial(""))
    assert inicial != tmp_path
    assert inicial in (Path.home() / "Documents", Path.home())


def test_dialogos_abrem_na_ultima_pasta_usada(tmp_path):
    assert pasta_inicial(str(tmp_path)) == str(tmp_path)


def test_ultima_pasta_apagada_volta_para_documentos(tmp_path):
    assert pasta_inicial(str(tmp_path / "nao_existe")) != str(tmp_path / "nao_existe")


def test_icone_existe():
    assert recurso("icone.ico").exists()


def test_lista_de_espera_so_converte_ao_clicar(tmp_path, monkeypatch):
    """Adicionar não converte; repetidos não duplicam; Remover e Limpar mexem só na lista."""
    from conversor_markdown import motor
    monkeypatch.setattr(motor, "PASTA_CONFIG", tmp_path / "cfg")
    monkeypatch.setattr(motor, "ARQ_CONFIG", tmp_path / "cfg" / "config.json")
    from conversor_markdown.app import App

    arquivos = []
    for nome in ("a.txt", "b.txt", "c.txt"):
        (tmp_path / nome).write_text(nome, encoding="utf-8")
        arquivos.append((tmp_path / nome, None))
    app = App()
    try:
        app.withdraw()
        app.adicionar(arquivos)
        app.adicionar(arquivos[:1])                       # repetido
        assert app._contagem()["fila"] == 3
        assert app.btn_converter.cget("text") == "Converter (3)"
        assert not list(tmp_path.glob("*.md"))            # nada convertido ainda

        app.lista.selection_set(app.lista.get_children()[0])
        app.remover()
        assert app._contagem()["fila"] == 2
        assert (tmp_path / "a.txt").exists()              # remover da lista não apaga o arquivo

        app.limpar()
        assert not app.itens and app.btn_converter.cget("state") == "disabled"
    finally:
        app.destroy()
