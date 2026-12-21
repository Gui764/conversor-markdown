# -*- mode: python ; coding: utf-8 -*-
# Receita do PyInstaller para gerar dist/ConversorMarkdown.exe
#   pyinstaller --noconfirm ConversorMarkdown.spec
import re
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)

RAIZ = Path(SPECPATH)
VERSAO = re.search(r'__version__ = "([^"]+)"',
                   (RAIZ / "src/conversor_markdown/__init__.py").read_text(encoding="utf-8"))[1]
v4 = tuple(int(n) for n in (VERSAO.split(".") + ["0"] * 4)[:4])

datas = [(str(RAIZ / "assets/icone.ico"), "assets")]
binaries = []
hiddenimports = []
datas += collect_data_files("pdfminer")
# MarkItDown e seus conversores, interface (temas do customtkinter, binários do tkdnd),
# detecção do tema do Windows, OCR do Windows e áudio
for pacote in ("markitdown", "magika", "onnxruntime", "mammoth", "pptx",
               "customtkinter", "darkdetect", "tkinterdnd2", "winrt", "speech_recognition",
               "pypdfium2", "pypdfium2_raw"):   # OCR de PDF: desenha as páginas (pdfium.dll)
    d, b, h = collect_all(pacote)
    datas += d
    binaries += b
    hiddenimports += h

versao_arquivo = VSVersionInfo(
    ffi=FixedFileInfo(filevers=v4, prodvers=v4),
    kids=[
        StringFileInfo([StringTable("041604B0", [
            StringStruct("CompanyName", "Guilherme"),
            StringStruct("FileDescription", "Conversor Markdown"),
            StringStruct("FileVersion", VERSAO),
            StringStruct("InternalName", "ConversorMarkdown"),
            StringStruct("LegalCopyright", "© 2026 Guilherme. Licença MIT."),
            StringStruct("OriginalFilename", "ConversorMarkdown.exe"),
            StringStruct("ProductName", "Conversor Markdown"),
            StringStruct("ProductVersion", VERSAO),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0416, 1200])]),
    ],
)

a = Analysis(
    [str(RAIZ / "src/conversor_markdown/__main__.py")],
    pathex=[str(RAIZ / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ConversorMarkdown",
    icon=str(RAIZ / "assets/icone.ico"),
    version=versao_arquivo,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
