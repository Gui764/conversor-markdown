"""Conversor para Markdown usando o MarkItDown da Microsoft.

Uso:
  - Arraste arquivos ou pastas para dentro da janela, use "Adicionar arquivos" / "Adicionar pasta",
    ou arraste arquivos para cima do ícone do .exe: eles entram na lista como "Na fila";
  - Clique em "Converter" para converter a fila.
"""

import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

from conversor_markdown import NOME, __version__
from conversor_markdown.motor import PASTA_CONFIG, Config, Conversor, Resultado, ocr_disponivel


def recurso(nome: str) -> Path:
    """Caminho de um arquivo de assets/, tanto rodando do código quanto de dentro do .exe."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / "assets" / nome

TIPOS = [
    ("Arquivos suportados",
     "*.pdf *.docx *.pptx *.xlsx *.xls *.csv *.json *.xml *.html *.htm *.txt *.epub "
     "*.zip *.msg *.ipynb *.jpg *.jpeg *.png *.bmp *.gif *.tif *.tiff "
     "*.wav *.flac *.aiff *.mp3 *.m4a"),
    ("Todos os arquivos", "*.*"),
]

# Cores: (modo claro, modo escuro)
BG = ("#f3f4f6", "#151619")
CARD = ("#ffffff", "#1f2024")
BORDA = ("#e3e5e9", "#2d2f34")
TEXTO = ("#1d1f23", "#e8e9ec")
SUAVE = ("#6b7280", "#9aa0a8")
ACENTO = ("#2563eb", "#4f8cff")
ACENTO_HOVER = ("#1d4ed8", "#3b78f0")
ACENTO_FUNDO = ("#eef3ff", "#1c2333")
SECUNDARIO = ("#eef0f3", "#2a2c31")
SECUNDARIO_HOVER = ("#e2e5ea", "#34363c")
# Botões de ação: texto sempre branco; desligado = fundo mais apagado, não texto apagado.
BRANCO = "#ffffff"
BOTAO = ("#4b5563", "#3d4048")
BOTAO_HOVER = ("#374151", "#4a4e57")
BOTAO_OFF = ("#a8aeb8", "#2c2e34")
ACENTO_OFF = ("#93b4f5", "#30497a")
BRANCO_OFF = (BRANCO, "#c4c8cf")
SELECAO = ("#dbe7ff", "#24324d")
OK = ("#15803d", "#4ade80")
ERRO = ("#b91c1c", "#f87171")
ANDAMENTO = ("#a16207", "#facc15")

STATUS = {
    "fila": ("•  Na fila", "suave"),
    "andamento": ("⟳  Convertendo", "andamento"),
    "ok": ("✓  {metodo}", "ok"),
    "ignorado": ("–  Ignorado", "suave"),
    "erro": ("✕  Erro", "erro"),
}


LIMITE_PREVIA = 200 * 1024          # caracteres mostrados na pré-visualização
LINHA_SEM_REALCE = 2000             # linhas maiores que isso não ganham cores (evita travar a janela)
LIXO_DO_SISTEMA = {"desktop.ini", "thumbs.db", ".ds_store"}
# Repetições limitadas ({1,N}) evitam o retrocesso quadrático que travava a prévia em linhas longas.
RE_REALCE = re.compile(r"\*\*([^\n]{1,500}?)\*\*|\[([^\]\n]{1,300})\]\(([^)\n]{1,1000})\)")


def explorer() -> str:
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "explorer.exe")


def listar_arquivos(raiz: Path, saida: Path | None = None) -> list[Path]:
    """Arquivos de uma pasta e subpastas, sem .md, sem a pasta de saída e sem arquivos de sistema
    (desktop.ini, Thumbs.db, temporários do Office "~$..." e ocultos começando com ponto)."""
    achados = []
    for pasta, subpastas, nomes in os.walk(raiz, onerror=lambda _e: None):
        atual = Path(pasta)
        if saida and (atual == saida or saida in atual.parents):
            subpastas.clear()
            continue
        subpastas[:] = [d for d in subpastas if not d.startswith(".")]
        for nome in nomes:
            if (nome.lower() in LIXO_DO_SISTEMA or nome.startswith(("~$", "."))
                    or nome.lower().endswith(".md")):
                continue
            achados.append(atual / nome)
    return sorted(achados)


def ler_previa(md: Path) -> tuple[str, bool]:
    """Lê só o começo do .md para a pré-visualização. Devolve (texto, cortado)."""
    with open(md, encoding="utf-8", errors="replace") as f:
        texto = f.read(LIMITE_PREVIA + 1)
    return texto[:LIMITE_PREVIA], len(texto) > LIMITE_PREVIA


TEMAS = {"Sistema": "sistema", "Claro": "claro", "Escuro": "escuro"}
MODO_CTK = {"sistema": "system", "claro": "light", "escuro": "dark"}


def pasta_inicial(ultima: str) -> str:
    """Onde os diálogos abrem: a última pasta usada, ou Documentos (nunca a pasta de onde o .exe foi iniciado)."""
    if ultima and Path(ultima).is_dir():
        return ultima
    docs = Path.home() / "Documents"
    return str(docs if docs.is_dir() else Path.home())


def escuro() -> bool:
    return ctk.get_appearance_mode() == "Dark"


def cor(par) -> str:
    return par[1] if escuro() else par[0]


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        self.cfg = Config.carregar()
        if self.cfg.tema not in MODO_CTK:
            self.cfg.tema = "sistema"
        ctk.set_appearance_mode(MODO_CTK[self.cfg.tema])
        super().__init__(fg_color=BG)
        self.TkdndVersion = TkinterDnD._require(self)

        self.conversor = Conversor()
        self.fila: queue.Queue = queue.Queue()
        self.ocupado = False
        self.lendo_pastas = False
        self.cancelar = threading.Event()
        self.ultimo_md: Path | None = None
        self.itens: dict[str, dict] = {}          # id da linha -> {"md": Path|None, "info": str}

        self.title(NOME)
        icone = recurso("icone.ico")
        if icone.exists():
            self.iconbitmap(default=str(icone))
            self.after(300, lambda: self.iconbitmap(str(icone)))   # o customtkinter troca o ícone ao abrir
        self.minsize(940, 660)
        self._posicionar()
        self.protocol("WM_DELETE_WINDOW", self.fechar)

        self.f_titulo = ctk.CTkFont("Segoe UI Semibold", 22)
        self.f_secao = ctk.CTkFont("Segoe UI Semibold", 14)
        self.f_normal = ctk.CTkFont("Segoe UI", 13)
        self.f_pequena = ctk.CTkFont("Segoe UI", 12)

        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self._montar()
        self.aplicar_tema()
        self._modo_atual = ctk.get_appearance_mode()
        self.after(100, self._ler_fila)
        self.after(1000, self._vigiar_tema)

        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<DropEnter>>", lambda e: self._destacar_drop(True))
        self.dnd_bind("<<DropLeave>>", lambda e: self._destacar_drop(False))
        self.dnd_bind("<<Drop>>", self._soltou)

    def _posicionar(self):
        """Usa o tamanho/posição salvos, mas sempre com a janela inteira visível; senão centraliza."""
        m = re.fullmatch(r"(\d+)x(\d+)(?:\+(-?\d+)\+(-?\d+))?", self.cfg.geometria or "")
        w, h = (int(m[1]), int(m[2])) if m else (1100, 700)
        escala = ctk.ScalingTracker.get_window_scaling(self)
        # área útil (sem a barra de tarefas), em pixels lógicos do customtkinter
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)   # SPI_GETWORKAREA
            ax, ay, aw, ah = r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            ax, ay, aw, ah = 0, 0, self.winfo_screenwidth(), self.winfo_screenheight() - 48
        ax, ay, aw, ah = (int(v / escala) for v in (ax, ay, aw, ah))
        margem = 40                                  # barra de título e bordas
        w, h = min(w, aw - 16), min(h, ah - margem)
        if m and m[3] is not None:
            x, y = int(m[3]), int(m[4])
        else:
            x, y = ax + (aw - w) // 2, ay + (ah - h - margem) // 2
        x = max(ax, min(x, ax + aw - w))
        y = max(ay, min(y, ay + ah - h - margem))
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ================================================================ montagem
    def _card(self, master, **kw):
        # bg_color explícito: dentro do PanedWindow (tk puro) os cantos ficariam claros
        return ctk.CTkFrame(master, fg_color=CARD, bg_color=BG, corner_radius=12,
                            border_width=1, border_color=BORDA, **kw)

    def _montar(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- cabeçalho
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(16, 8))
        ctk.CTkLabel(topo, text=NOME, font=self.f_titulo, text_color=TEXTO).pack(side="left")
        ctk.CTkLabel(topo, text=f" v{__version__}", font=self.f_pequena,
                     text_color=SUAVE).pack(side="left", pady=(8, 0))
        ctk.CTkLabel(topo, text="   PDF, Word, Excel, PowerPoint, HTML, imagens, áudio e mais  →  .md",
                     font=self.f_pequena, text_color=SUAVE).pack(side="left", pady=(6, 0))
        self.seg_tema = ctk.CTkSegmentedButton(
            topo, values=list(TEMAS), font=self.f_pequena, command=self.trocar_tema,
            selected_color=ACENTO, selected_hover_color=ACENTO_HOVER,
            unselected_color=SECUNDARIO, unselected_hover_color=SECUNDARIO_HOVER,
            fg_color=SECUNDARIO, text_color=TEXTO)
        self.seg_tema.set({v: k for k, v in TEMAS.items()}[self.cfg.tema])
        self.seg_tema.pack(side="right")
        ctk.CTkLabel(topo, text="Tema", font=self.f_pequena, text_color=SUAVE).pack(side="right", padx=(0, 8))

        # ---- barra lateral
        lado = ctk.CTkFrame(self, fg_color="transparent", width=310)
        lado.grid(row=1, column=0, sticky="nsew", padx=(20, 10), pady=(0, 20))
        lado.grid_propagate(False)
        lado.grid_columnconfigure(0, weight=1)

        self.drop = ctk.CTkFrame(lado, fg_color=ACENTO_FUNDO, corner_radius=12,
                                 border_width=2, border_color=BORDA)
        self.drop.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(self.drop, text="⤓", font=ctk.CTkFont("Segoe UI Symbol", 36),
                     text_color=ACENTO).pack(pady=(18, 0))
        ctk.CTkLabel(self.drop, text="Arraste arquivos ou pastas aqui",
                     font=self.f_secao, text_color=TEXTO).pack()
        ctk.CTkLabel(self.drop, text="Eles entram na lista; depois clique em Converter.",
                     font=self.f_pequena, text_color=SUAVE).pack(pady=(0, 10))
        self.btn_arquivos = ctk.CTkButton(self.drop, text="Adicionar arquivos", height=36,
                                          font=self.f_normal, fg_color=ACENTO, hover_color=ACENTO_HOVER,
                                          text_color=BRANCO, command=self.escolher)
        self.btn_arquivos.pack(fill="x", padx=18)
        self.btn_pasta = ctk.CTkButton(self.drop, text="Adicionar pasta", height=36, font=self.f_normal,
                                       fg_color=CARD, hover_color=SECUNDARIO_HOVER, text_color=TEXTO,
                                       border_width=1, border_color=BORDA, command=self.escolher_pasta)
        self.btn_pasta.pack(fill="x", padx=18, pady=(8, 18))

        # onde salvar
        c = self._card(lado)
        c.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        ctk.CTkLabel(c, text="Onde salvar", font=self.f_secao, text_color=TEXTO).pack(anchor="w", padx=16, pady=(12, 6))
        self.seg_saida = ctk.CTkSegmentedButton(
            c, values=["Ao lado do original", "Em uma pasta"], font=self.f_pequena,
            selected_color=ACENTO, selected_hover_color=ACENTO_HOVER,
            unselected_color=SECUNDARIO, unselected_hover_color=SECUNDARIO_HOVER,
            fg_color=SECUNDARIO, text_color=(TEXTO[0], TEXTO[1]), command=self._mudou_saida)
        self.seg_saida.pack(fill="x", padx=16)
        linha = ctk.CTkFrame(c, fg_color="transparent")
        linha.pack(fill="x", padx=16, pady=(8, 12))
        self.lbl_saida = ctk.CTkLabel(linha, text="", font=self.f_pequena, text_color=SUAVE,
                                      justify="left", anchor="w", wraplength=190)
        self.lbl_saida.pack(side="left", fill="x", expand=True)
        self.btn_alterar = ctk.CTkButton(linha, text="Alterar...", width=70, height=26, font=self.f_pequena,
                                         fg_color="transparent", hover_color=SECUNDARIO_HOVER,
                                         text_color=ACENTO, command=self.escolher_saida)
        self.btn_alterar.pack(side="right")
        self._atualizar_saida()

        # recursos
        c = self._card(lado)
        c.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        ctk.CTkLabel(c, text="Recursos extras", font=self.f_secao,
                     text_color=TEXTO).pack(anchor="w", padx=16, pady=(12, 4))
        self.var_ocr = tk.BooleanVar(value=self.cfg.ocr)
        self.var_audio = tk.BooleanVar(value=self.cfg.audio)
        for n, (var, titulo, ajuda, acao) in enumerate((
            (self.var_ocr, "Ler texto de imagens (OCR)",
             "Imagens e PDFs digitalizados. Offline, usando o OCR do próprio Windows.",
             self._mudou_ocr),
            (self.var_audio, "Transcrever áudio", "Envia o áudio ao Google para transcrever. "
                                                  "Aceita .wav e .flac; .mp3 precisa do ffmpeg.",
             self._salvar_opcoes),
        )):
            ctk.CTkSwitch(c, text=titulo, variable=var, command=acao, font=self.f_normal,
                          text_color=TEXTO, progress_color=ACENTO).pack(anchor="w", padx=16, pady=(8, 0))
            ctk.CTkLabel(c, text=ajuda, font=self.f_pequena, text_color=SUAVE, justify="left",
                         anchor="w", wraplength=220).pack(anchor="w", padx=(68, 12), pady=(0, 14 if n else 0))

        # ---- área principal: lista em cima, prévia embaixo
        self.split = tk.PanedWindow(self, orient="vertical", sashwidth=12, borderwidth=0, opaqueresize=True)
        self.split.grid(row=1, column=1, sticky="nsew", padx=(10, 20), pady=(0, 20))

        # lista
        cl = self._card(self.split)
        cab = ctk.CTkFrame(cl, fg_color="transparent")
        cab.pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(cab, text="Arquivos", font=self.f_secao, text_color=TEXTO).pack(side="left")
        self.lbl_resumo = ctk.CTkLabel(cab, text="", font=self.f_pequena, text_color=SUAVE)
        self.lbl_resumo.pack(side="left", padx=12)

        acoes = ctk.CTkFrame(cl, fg_color="transparent")
        acoes.pack(fill="x", padx=16, pady=(2, 4))
        secundario = dict(height=32, font=self.f_pequena, fg_color=BOTAO_OFF, hover_color=BOTAO_HOVER,
                          text_color=BRANCO, text_color_disabled=BRANCO_OFF, state="disabled")
        self.btn_converter = ctk.CTkButton(acoes, text="Converter", height=32, width=130,
                                           font=ctk.CTkFont("Segoe UI Semibold", 13),
                                           fg_color=ACENTO_OFF, hover_color=ACENTO_HOVER,
                                           text_color=BRANCO, text_color_disabled=BRANCO_OFF,
                                           state="disabled", command=self.clicou_converter)
        self.btn_converter.pack(side="left")
        self.btn_remover = ctk.CTkButton(acoes, text="Remover", width=90, command=self.remover, **secundario)
        self.btn_remover.pack(side="left", padx=(8, 0))
        self.btn_limpar = ctk.CTkButton(acoes, text="Limpar lista", width=100, command=self.limpar, **secundario)
        self.btn_limpar.pack(side="left", padx=(8, 0))
        self.btn_abrir = ctk.CTkButton(acoes, text="Abrir pasta dos convertidos", command=self.abrir_pasta,
                                       **secundario)
        self.btn_abrir.pack(side="right")

        prog = ctk.CTkFrame(cl, fg_color="transparent")
        self.linha_prog = prog                  # só aparece quando há uma conversão
        self.barra = ctk.CTkProgressBar(prog, height=8, progress_color=ACENTO, fg_color=SECUNDARIO)
        self.barra.set(0)
        self.barra.pack(side="left", fill="x", expand=True)
        self.lbl_prog = ctk.CTkLabel(prog, text="", font=self.f_pequena, text_color=SUAVE, width=60, anchor="e")
        self.lbl_prog.pack(side="left", padx=(10, 0))

        corpo = tk.Frame(cl, borderwidth=0, highlightthickness=0)
        corpo.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        self.corpo_lista = corpo
        self.lista = ttk.Treeview(corpo, columns=("status", "saida"), show="tree headings",
                                  selectmode="extended", style="Lista.Treeview")
        self.lista.heading("#0", text="  Arquivo", anchor="w")
        self.lista.heading("status", text="Status", anchor="w")
        self.lista.heading("saida", text="Resultado", anchor="w")
        self.lista.column("#0", width=220, minwidth=120)
        self.lista.column("status", width=150, minwidth=110, stretch=False)
        self.lista.column("saida", width=260, minwidth=120)
        sb = ctk.CTkScrollbar(corpo, command=self.lista.yview, button_color=BORDA,
                              button_hover_color=SUAVE, fg_color="transparent")
        self.lista.configure(yscrollcommand=sb.set)
        self.lista.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.lista.bind("<<TreeviewSelect>>", self._mostrar_previa)
        self.lista.bind("<Double-1>", self._abrir_md)
        self.lista.bind("<Delete>", lambda _e: self.remover())
        self.lbl_vazio = ctk.CTkLabel(cl, text="Nenhum arquivo na lista.\n"
                                      "Arraste arquivos para cá ou use os botões ao lado,\n"
                                      "e depois clique em Converter.",
                                      font=self.f_normal, text_color=SUAVE, fg_color=CARD)
        self.lbl_vazio.place(relx=0.5, rely=0.58, anchor="center")
        self.split.add(cl, stretch="always", minsize=180)

        # prévia
        cp = self._card(self.split)
        cab = ctk.CTkFrame(cp, fg_color="transparent")
        cab.pack(fill="x", padx=16, pady=(12, 6))
        ctk.CTkLabel(cab, text="Pré-visualização", font=self.f_secao, text_color=TEXTO).pack(side="left")
        self.lbl_previa = ctk.CTkLabel(cab, text="", font=self.f_pequena, text_color=SUAVE)
        self.lbl_previa.pack(side="left", padx=12)
        self.btn_abrir_md = ctk.CTkButton(cab, text="Abrir", width=70, height=30, font=self.f_pequena,
                                          fg_color=BOTAO_OFF, hover_color=BOTAO_HOVER, text_color=BRANCO,
                                          text_color_disabled=BRANCO_OFF, state="disabled", command=self._abrir_md)
        self.btn_abrir_md.pack(side="right")
        self.btn_copiar = ctk.CTkButton(cab, text="Copiar", width=70, height=30, font=self.f_pequena,
                                        fg_color=BOTAO_OFF, hover_color=BOTAO_HOVER, text_color=BRANCO,
                                        text_color_disabled=BRANCO_OFF, state="disabled", command=self._copiar)
        self.btn_copiar.pack(side="right", padx=6)

        caixa = tk.Frame(cp, borderwidth=0, highlightthickness=0)
        caixa.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.caixa_previa = caixa
        self.previa = tk.Text(caixa, wrap="word", font=("Cascadia Mono", 10), state="disabled",
                              relief="flat", borderwidth=0, padx=12, pady=10, highlightthickness=0,
                              spacing1=2, spacing3=2)
        sb2 = ctk.CTkScrollbar(caixa, command=self.previa.yview, button_color=BORDA,
                               button_hover_color=SUAVE, fg_color="transparent")
        self.previa.configure(yscrollcommand=sb2.set)
        self.previa.pack(side="left", fill="both", expand=True)
        sb2.pack(side="left", fill="y")
        self.split.add(cp, stretch="always", minsize=150)

    # ================================================================ tema
    def aplicar_tema(self):
        s = self.style
        campo, texto, suave = cor(CARD), cor(TEXTO), cor(SUAVE)
        escala = ctk.ScalingTracker.get_window_scaling(self)
        s.configure("Lista.Treeview", background=campo, fieldbackground=campo, foreground=texto,
                    borderwidth=0, relief="flat", rowheight=int(30 * escala), font=("Segoe UI", 10))
        s.layout("Lista.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.map("Lista.Treeview", background=[("selected", cor(SELECAO))], foreground=[("selected", texto)])
        s.configure("Lista.Treeview.Heading", background=campo, foreground=suave, relief="flat",
                    borderwidth=0, font=("Segoe UI Semibold", 9), padding=(4, 6))
        s.map("Lista.Treeview.Heading", background=[("active", campo)], relief=[("active", "flat")])
        for tag, par in (("ok", TEXTO), ("erro", ERRO), ("andamento", ANDAMENTO), ("suave", SUAVE)):
            self.lista.tag_configure(tag, foreground=cor(par))

        self.split.configure(bg=cor(BG))
        self.corpo_lista.configure(bg=campo)
        self.caixa_previa.configure(bg=campo)
        self.previa.configure(bg=campo, fg=texto, insertbackground=texto,
                              selectbackground=cor(SELECAO), selectforeground=texto)
        self.previa.tag_configure("titulo1", font=("Segoe UI Semibold", 16), foreground=cor(ACENTO),
                                  spacing1=8, spacing3=4)
        self.previa.tag_configure("titulo2", font=("Segoe UI Semibold", 13), foreground=cor(ACENTO),
                                  spacing1=6, spacing3=2)
        self.previa.tag_configure("titulo3", font=("Segoe UI Semibold", 11), foreground=cor(ACENTO))
        self.previa.tag_configure("negrito", font=("Cascadia Mono", 10, "bold"))
        self.previa.tag_configure("link", foreground=cor(ACENTO), underline=True)
        self.previa.tag_configure("tabela", foreground=cor(TEXTO), background=cor(SECUNDARIO))
        self.previa.tag_configure("comentario", foreground=suave)
        self.previa.tag_configure("lista", foreground=cor(ACENTO))
        self.previa.tag_configure("aviso", font=("Segoe UI", 11), foreground=suave)
        self.previa.tag_configure("erro", font=("Segoe UI", 11), foreground=cor(ERRO))

    def trocar_tema(self, valor):
        self.cfg.tema = TEMAS[valor]
        ctk.set_appearance_mode(MODO_CTK[self.cfg.tema])
        self.aplicar_tema()
        self._modo_atual = ctk.get_appearance_mode()
        self.cfg.salvar()

    def _vigiar_tema(self):
        """No tema "Sistema", acompanha o Windows se ele mudar com o programa aberto.

        Os widgets do customtkinter mudam sozinhos; a lista e a prévia (tk/ttk) precisam ser repintadas.
        """
        modo = ctk.get_appearance_mode()
        if modo != self._modo_atual:
            self._modo_atual = modo
            self.aplicar_tema()
        self.after(1000, self._vigiar_tema)

    # ================================================================ opções
    def _atualizar_saida(self):
        if self.cfg.usar_pasta_saida and self.cfg.pasta_saida:
            self.seg_saida.set("Em uma pasta")
            self.lbl_saida.configure(text=self.cfg.pasta_saida)
            self.btn_alterar.pack(side="right")
        else:
            self.seg_saida.set("Ao lado do original")
            self.lbl_saida.configure(text="Cada .md fica na mesma pasta do arquivo original.")
            self.btn_alterar.pack_forget()

    def _mudou_saida(self, valor):
        if valor == "Em uma pasta":
            if self.cfg.pasta_saida or self.escolher_saida():
                self.cfg.usar_pasta_saida = True
        else:
            self.cfg.usar_pasta_saida = False
        self.cfg.salvar()
        self._atualizar_saida()

    def escolher_saida(self) -> bool:
        pasta = filedialog.askdirectory(title="Pasta onde salvar os .md",
                                        initialdir=pasta_inicial(self.cfg.pasta_saida or self.cfg.ultima_pasta))
        if not pasta:
            return False
        self.cfg.pasta_saida = str(Path(pasta))
        self.cfg.usar_pasta_saida = True
        self.cfg.salvar()
        self._atualizar_saida()
        return True

    def _salvar_opcoes(self):
        self.cfg.ocr = self.var_ocr.get()
        self.cfg.audio = self.var_audio.get()
        self.cfg.salvar()

    def _mudou_ocr(self):
        """Só avisa sobre o idioma do OCR quando o próprio OCR é ligado (não ao mexer em outra opção)."""
        self._salvar_opcoes()
        if self.cfg.ocr and not ocr_disponivel(self.cfg.idioma):
            messagebox.showwarning("OCR", "O OCR do Windows não está disponível para "
                                   f"{self.cfg.idioma}. Instale o idioma nas configurações do Windows.")

    # ================================================================ entrada de arquivos
    def _destacar_drop(self, ativo):
        self.drop.configure(border_color=ACENTO if ativo else BORDA)
        return "copy"

    def _soltou(self, evento):
        self._destacar_drop(False)
        caminhos = [Path(p) for p in self.tk.splitlist(evento.data)]
        if caminhos:
            self.cfg.ultima_pasta = str(caminhos[0].parent)
            self.receber(caminhos)
        return "copy"

    def _arquivos_da_pasta(self, raiz: Path) -> list[Path]:
        saida = Path(self.cfg.pasta_saida) if self.cfg.usar_pasta_saida and self.cfg.pasta_saida else None
        return listar_arquivos(raiz, saida)

    def receber(self, caminhos: list[Path], aviso_vazio: str = ""):
        """Recebe arquivos e pastas. Pastas são lidas numa thread, para a janela não congelar
        em pastas enormes ou de rede; o resultado volta pela fila e entra na lista."""
        if self.ocupado or self.lendo_pastas:
            messagebox.showinfo("Aguarde", "Espere a operação atual terminar para adicionar mais arquivos.")
            return
        arquivos = [(p, None) for p in caminhos if p.is_file()]
        pastas = [p for p in caminhos if p.is_dir()]
        if not pastas:
            if arquivos:
                self.adicionar(arquivos)
            return
        self.lendo_pastas = True
        self._botoes(True)
        self.lbl_resumo.configure(text="Lendo a pasta...")

        def varrer():
            tarefas = list(arquivos)
            try:
                for pasta in pastas:
                    tarefas += [(a, pasta) for a in self._arquivos_da_pasta(pasta)]
            finally:
                self.fila.put(("lidos", tarefas, aviso_vazio))

        threading.Thread(target=varrer, daemon=True).start()

    def _lidos(self, tarefas, aviso_vazio):
        self.lendo_pastas = False
        if tarefas:
            self.adicionar(tarefas)
        else:
            self._atualizar_resumo()
            self._botoes(True)
            if aviso_vazio:
                messagebox.showinfo("Adicionar pasta", aviso_vazio)

    def escolher(self):
        arquivos = filedialog.askopenfilenames(title="Escolha os arquivos", filetypes=TIPOS,
                                               initialdir=pasta_inicial(self.cfg.ultima_pasta))
        if arquivos:
            self.cfg.ultima_pasta = str(Path(arquivos[0]).parent)
            self.adicionar([(Path(a), None) for a in arquivos])

    def escolher_pasta(self):
        pasta = filedialog.askdirectory(title="Escolha a pasta", initialdir=pasta_inicial(self.cfg.ultima_pasta))
        if not pasta:
            return
        raiz = Path(pasta)
        self.cfg.ultima_pasta = str(raiz)
        self.receber([raiz], aviso_vazio="Nenhum arquivo para converter nessa pasta.")

    # ================================================================ lista de espera
    def adicionar(self, tarefas):
        """Coloca arquivos na lista com o status "Na fila". Nada é convertido até clicar em Converter."""
        if self.ocupado:
            messagebox.showinfo("Aguarde", "Espere a conversão atual terminar para adicionar mais arquivos.")
            return
        por_caminho = {str(i["arq"]).lower(): iid for iid, i in self.itens.items()}
        for arq, raiz in tarefas:
            iid = por_caminho.get(str(arq).lower())
            if iid is None:                       # arquivo novo: entra no fim da lista
                iid = self.lista.insert("", "end", text="  " + arq.name)
                por_caminho[str(arq).lower()] = iid
            self.itens[iid] = {"arq": arq, "raiz": raiz, "estado": "fila", "md": None,
                               "info": "Na fila. Clique em Converter para gerar o .md."}
            texto, tag = STATUS["fila"]
            self.lista.item(iid, values=(texto, ""), tags=(tag,))
        if self.itens:
            self.lbl_vazio.place_forget()
        self._recalcular_ultimo_md()
        self._atualizar_resumo()
        self._botoes(True)

    def remover(self):
        if self.ocupado:
            return
        for iid in self.lista.selection():
            self.lista.delete(iid)
            self.itens.pop(iid, None)
        self._depois_de_mudar_lista()

    def _recalcular_ultimo_md(self):
        """O botão "Abrir pasta dos convertidos" só aponta para arquivos que ainda estão na lista."""
        mds = [i["md"] for i in self.itens.values() if i["estado"] == "ok" and i["md"]]
        self.ultimo_md = mds[-1] if mds else None

    def limpar(self):
        if self.ocupado:
            return
        self.lista.delete(*self.lista.get_children())
        self.itens.clear()
        self._depois_de_mudar_lista()

    def _depois_de_mudar_lista(self):
        self._recalcular_ultimo_md()
        self._mostrar_texto("", "")
        if not self.itens:
            self.lbl_vazio.place(relx=0.5, rely=0.58, anchor="center")
            if self.linha_prog.winfo_ismapped():
                self.linha_prog.pack_forget()
        self._atualizar_resumo()
        self._botoes(True)

    def _contagem(self) -> dict:
        c = {"fila": 0, "ok": 0, "ignorado": 0, "erro": 0}
        for item in self.itens.values():
            if item["estado"] in c:
                c[item["estado"]] += 1
        return c

    def _atualizar_resumo(self):
        c = self._contagem()
        partes = []
        if c["fila"]:
            partes.append(f"{c['fila']} na fila")
        if c["ok"]:
            partes.append(f"{c['ok']} convertido{'s' if c['ok'] != 1 else ''}")
        if c["ignorado"]:
            partes.append(f"{c['ignorado']} ignorado{'s' if c['ignorado'] != 1 else ''}")
        if c["erro"]:
            partes.append(f"{c['erro']} com erro")
        self.lbl_resumo.configure(text="  ·  ".join(partes))
        if self.ocupado:
            self.btn_converter.configure(text="Cancelando..." if self.cancelar.is_set() else "Cancelar")
        else:
            self.btn_converter.configure(text=f"Converter ({c['fila']})" if c["fila"] else "Converter")

    # ================================================================ conversão
    def clicou_converter(self):
        """O mesmo botão converte a fila ou, durante a conversão, cancela o que ainda falta."""
        if self.ocupado:
            self.cancelar.set()
            self._atualizar_resumo()
            self.btn_converter.configure(text="Cancelando...")
            self.lbl_resumo.configure(text="Cancelando: termina o arquivo atual e para.")
        else:
            self.converter_fila()

    def converter_fila(self):
        """Converte todos os arquivos com status "Na fila"."""
        if self.ocupado or self.lendo_pastas:
            return
        lote = [(iid, i["arq"], i["raiz"]) for iid, i in self.itens.items() if i["estado"] == "fila"]
        if not lote:
            return
        self.ocupado = True
        self.cancelar.clear()
        for iid, _, _ in lote:
            self.itens[iid]["estado"] = "andamento"
        self._botoes(False)
        self.btn_converter.configure(text="Cancelar")
        self.barra.set(0)
        self.lbl_prog.configure(text=f"0 / {len(lote)}")
        if not self.linha_prog.winfo_ismapped():
            self.linha_prog.pack(fill="x", padx=16, pady=(4, 4), before=self.corpo_lista)
        self.lbl_resumo.configure(text="Convertendo...")
        cfg = Config(**vars(self.cfg))          # cópia: mudanças na tela não afetam o lote
        threading.Thread(target=self._trabalhar, args=(lote, cfg), daemon=True).start()

    def _trabalhar(self, lote, cfg):
        """Roda numa thread. Sempre termina mandando "fim", mesmo se algo inesperado acontecer,
        para a janela nunca ficar presa em "convertendo"."""
        cont = {"ok": 0, "erro": 0, "ignorado": 0}
        try:
            for i, (iid, arq, raiz) in enumerate(lote, 1):
                if self.cancelar.is_set():
                    self.fila.put(("cancelados", [iid for iid, _, _ in lote[i - 1:]]))
                    break
                self.fila.put(("andamento", iid))
                try:
                    r = self.conversor.converter(arq, cfg, raiz, self.cancelar)
                except BaseException as e:        # noqa: BLE001 - qualquer falha vira erro do arquivo
                    r = Resultado(origem=arq, erro=f"{type(e).__name__}: {e}")
                cont["ok" if r.ok else "ignorado" if r.ignorado else "erro"] += 1
                self.fila.put(("resultado", iid, r, i, len(lote)))
        finally:
            self.fila.put(("fim", cont))

    def _ler_fila(self):
        """Lê as mensagens da thread de conversão. Um erro numa mensagem é registrado e não
        impede a leitura das próximas."""
        try:
            while True:
                try:
                    msg = self.fila.get_nowait()
                except queue.Empty:
                    break
                try:
                    self._tratar_mensagem(msg)
                except Exception:
                    self.report_callback_exception(*sys.exc_info())
                    if msg[0] == "fim":
                        self.ocupado = False
                        self._botoes(True)
        finally:
            self.after(100, self._ler_fila)

    def _tratar_mensagem(self, msg):
        tipo = msg[0]
        if tipo == "andamento":
            if self.lista.exists(msg[1]):
                texto, tag = STATUS["andamento"]
                self.lista.item(msg[1], values=(texto, ""), tags=(tag,))
                self.lista.see(msg[1])
        elif tipo == "resultado":
            self._resultado(*msg[1:])
        elif tipo == "cancelados":
            texto, tag = STATUS["fila"]
            for iid in msg[1]:
                if iid in self.itens:
                    self.itens[iid]["estado"] = "fila"
                    self.lista.item(iid, values=(texto, ""), tags=(tag,))
        elif tipo == "fim":
            self._fim(msg[1])
        elif tipo == "lidos":
            self._lidos(*msg[1:])

    def _resultado(self, iid, r, i, total):
        self.barra.set(i / total)
        self.lbl_prog.configure(text=f"{i} / {total}")
        item = self.itens.get(iid)
        if item is None:                          # removido da lista (não deveria acontecer durante a conversão)
            return
        if r.ok:
            texto, tag = STATUS["ok"]
            texto = texto.format(metodo="OCR" if r.metodo == "OCR" else
                                 "Transcrito" if r.metodo == "Transcrição" else "Convertido")
            item.update(estado="ok", md=r.destino, info="")
            self.ultimo_md = r.destino
            saida = r.destino.name
        elif r.ignorado:
            texto, tag = STATUS["ignorado"]
            saida = r.ignorado[0].upper() + r.ignorado[1:]
            item.update(estado="ignorado", md=None,
                        info=f"Arquivo ignorado: {r.ignorado}.\n\n"
                             "Ative o recurso em \"Recursos extras\", adicione o arquivo de novo "
                             "e clique em Converter.")
        else:
            texto, tag = STATUS["erro"]
            saida = r.erro
            item.update(estado="erro", md=None, info=f"Não foi possível converter {r.origem.name}:\n\n{r.erro}")
        self.lista.item(iid, values=(texto, saida), tags=(tag,))
        if r.ok and not self.lista.selection():
            self.lista.selection_set(iid)

    def _fim(self, _cont):
        self.ocupado = False
        self.cancelar.clear()
        texto_fila, tag_fila = STATUS["fila"]
        for iid, item in self.itens.items():    # segurança: nada fica preso em "andamento"
            if item["estado"] == "andamento":
                item["estado"] = "fila"
                self.lista.item(iid, values=(texto_fila, ""), tags=(tag_fila,))
        self._atualizar_resumo()
        self.lista.yview_moveto(0)
        self._botoes(True)
        self._mostrar_previa()
        self.cfg.salvar()

    def _botoes(self, ativos):
        """Habilita cada botão conforme o estado: durante a conversão, a lista não pode mudar."""
        livre = ativos and not self.ocupado and not self.lendo_pastas
        estado = "normal" if livre else "disabled"
        self.btn_arquivos.configure(state=estado)
        self.btn_pasta.configure(state=estado)
        # durante a conversão o botão fica ligado, como "Cancelar"
        self._ativar(self.btn_converter, self.ocupado or (livre and self._contagem()["fila"]))
        self._ativar(self.btn_remover, livre and self.itens)
        self._ativar(self.btn_limpar, livre and self.itens)
        self._ativar(self.btn_abrir, livre and self.ultimo_md)

    def _ativar(self, botao, ativo):
        """Liga ou desliga um botão de ação, trocando o fundo para deixar o estado visível."""
        principal = botao is self.btn_converter
        if ativo:
            cor = ACENTO if principal else BOTAO
        else:
            cor = ACENTO_OFF if principal else BOTAO_OFF
        botao.configure(state="normal" if ativo else "disabled", fg_color=cor)

    # ================================================================ prévia
    def _item_selecionado(self):
        sel = self.lista.selection()
        return self.itens.get(sel[0]) if sel else None

    def _md_selecionado(self) -> Path | None:
        item = self._item_selecionado()
        return item["md"] if item else None

    def _mostrar_previa(self, _evento=None):
        item = self._item_selecionado()
        if not item:
            return
        md = item["md"]
        if md:
            try:
                texto, cortado = ler_previa(md)
            except OSError as e:
                self._mostrar_texto(f"Não foi possível abrir {md.name}:\n\n{e}", "", "erro")
                return
            self._mostrar_texto(texto, md.name, cortado=cortado)
        else:
            self._mostrar_texto(item["info"], "", "erro" if item["estado"] == "erro" else "aviso")

    def _mostrar_texto(self, texto, nome, tag_unica=None, cortado=False):
        tem_md = bool(nome)
        self.lbl_previa.configure(text=nome)
        self._ativar(self.btn_copiar, tem_md)
        self._ativar(self.btn_abrir_md, tem_md)
        p = self.previa
        p.configure(state="normal")
        p.delete("1.0", "end")
        if tag_unica:
            p.insert("1.0", texto, tag_unica)
        else:
            if tem_md and not texto.strip():
                p.insert("1.0", "(o arquivo convertido ficou vazio)", "aviso")
            for linha in texto.splitlines(keepends=True):
                self._inserir_linha(linha)
            if cortado:
                p.insert("end", f"\n\n(pré-visualização cortada nos primeiros {LIMITE_PREVIA // 1024} KB; "
                                "use Abrir para ver o arquivo inteiro)\n", "aviso")
        p.configure(state="disabled")

    def _inserir_linha(self, linha):
        p = self.previa
        if len(linha) > LINHA_SEM_REALCE:          # linha enorme: sem cores, para não travar a janela
            p.insert("end", linha)
            return
        m = re.match(r"(#{1,6})\s", linha)
        if m:
            p.insert("end", linha, f"titulo{min(len(m.group(1)), 3)}")
            return
        if linha.lstrip().startswith("|"):
            p.insert("end", linha, "tabela")
            return
        if linha.lstrip().startswith("<!--"):
            p.insert("end", linha, "comentario")
            return
        m = re.match(r"(\s*(?:[*+-]|\d+\.)\s)", linha)
        if m:
            p.insert("end", m.group(1), "lista")
            linha = linha[m.end():]
        pos = 0
        for m in RE_REALCE.finditer(linha):
            p.insert("end", linha[pos:m.start()])
            p.insert("end", m.group(0), "negrito" if m.group(1) else "link")
            pos = m.end()
        p.insert("end", linha[pos:])

    def _copiar(self):
        md = self._md_selecionado()
        if not md:
            return
        try:
            texto = md.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            messagebox.showerror("Copiar", f"Não foi possível ler {md.name}:\n\n{e}")
            return
        self.clipboard_clear()
        self.clipboard_append(texto)
        self.btn_copiar.configure(text="Copiado ✓")
        self.after(1500, lambda: self.btn_copiar.configure(text="Copiar"))

    def _abrir_md(self, _evento=None):
        md = self._md_selecionado()
        if not (md and md.exists()):
            return
        try:
            os.startfile(md)
        except OSError:
            # Sem programa associado a .md no Windows: mostra o arquivo no Explorer.
            messagebox.showinfo("Abrir", "O Windows não tem um programa para abrir arquivos .md.\n"
                                "Vou mostrar o arquivo na pasta; escolha um programa com o botão direito "
                                "> Abrir com.")
            self._mostrar_no_explorer(md)

    def _mostrar_no_explorer(self, md: Path):
        try:
            subprocess.Popen([explorer(), "/select,", str(md)])
        except OSError as e:
            messagebox.showerror("Abrir pasta", f"Não foi possível abrir o Explorer:\n\n{e}")

    def abrir_pasta(self):
        """Abre o Explorer na pasta do .md selecionado (ou do último), com ele marcado."""
        md = self._md_selecionado() or self.ultimo_md
        if md and md.exists():
            self._mostrar_no_explorer(md)
        elif md and md.parent.exists():
            try:
                subprocess.Popen([explorer(), str(md.parent)])     # abre a pasta (o .md foi apagado)
            except OSError as e:
                messagebox.showerror("Abrir pasta", f"Não foi possível abrir o Explorer:\n\n{e}")
        else:
            messagebox.showinfo("Abrir pasta", "Nenhum arquivo convertido ainda.")

    def report_callback_exception(self, tipo, valor, tb):
        """Erros inesperados da janela: grava em erros.log e avisa (o .exe não tem console)."""
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        try:
            PASTA_CONFIG.mkdir(parents=True, exist_ok=True)
            with open(PASTA_CONFIG / "erros.log", "a", encoding="utf-8") as f:
                f.write(f"--- {NOME} {__version__}\n{texto}\n")
        except OSError:
            pass
        messagebox.showerror(f"{NOME}: erro inesperado",
                             f"{valor}\n\nOs detalhes foram salvos em:\n{PASTA_CONFIG / 'erros.log'}")

    def fechar(self):
        if self.ocupado and not messagebox.askyesno(
                "Conversão em andamento",
                "Ainda há arquivos sendo convertidos.\n\nFechar mesmo assim? "
                "O arquivo atual não será salvo; os já convertidos ficam salvos."):
            return
        self.cancelar.set()
        if self.state() == "normal":
            self.cfg.geometria = self.geometry()
        self.cfg.salvar()
        self.destroy()


def main():
    app = App()
    # Arquivos arrastados para o ícone do .exe chegam como argumentos
    args = [Path(a) for a in sys.argv[1:]]
    if args:                                  # entram na lista; a conversão começa pelo botão Converter
        app.after(300, lambda: app.receber(args))
    app.mainloop()


def iniciar():
    """Abre o programa mostrando qualquer erro inesperado numa janela (o .exe não tem console)."""
    try:
        main()
    except Exception:
        messagebox.showerror(f"{NOME} {__version__}: erro", traceback.format_exc())


if __name__ == "__main__":
    iniciar()
