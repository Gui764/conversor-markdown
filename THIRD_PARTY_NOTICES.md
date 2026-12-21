# Avisos de terceiros

O código do Conversor Markdown é distribuído sob a [licença MIT](LICENSE). O executável `ConversorMarkdown.exe` inclui os componentes de terceiros abaixo, cada um sob a sua própria licença. Os textos completos das licenças acompanham cada pacote (no PyPI e nos repositórios indicados).

## Componente principal

| Componente | Autor | Licença | Uso no programa |
|---|---|---|---|
| [MarkItDown](https://github.com/microsoft/markitdown) | Microsoft Corporation | MIT | Conversão de todos os formatos para Markdown |

## Interface

| Componente | Licença | Uso |
|---|---|---|
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) | MIT | Visual moderno e modo escuro |
| [darkdetect](https://github.com/albertosottile/darkdetect) | BSD-3-Clause | Detectar o tema do Windows |
| [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) e [tkdnd](https://github.com/petasis/tkdnd) | MIT / BSD | Arrastar e soltar arquivos na janela |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | Imagens |
| Python, Tcl/Tk | PSF License / licença Tcl/Tk (BSD) | Linguagem e janelas |

## Formatos e conteúdo

| Componente | Licença | Uso |
|---|---|---|
| [Magika](https://github.com/google/magika) | Apache-2.0 | Identificar o tipo de arquivo |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | MIT | Usado pelo Magika |
| [pdfminer.six](https://github.com/pdfminer/pdfminer.six) | MIT | PDF |
| [mammoth](https://github.com/mwilliamson/python-mammoth) | BSD-2-Clause | Word (.docx) |
| [python-pptx](https://github.com/scanny/python-pptx) | MIT | PowerPoint (.pptx) |
| [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl) | MIT | Excel (.xlsx) |
| [xlrd](https://github.com/python-excel/xlrd) | BSD | Excel antigo (.xls) |
| [pandas](https://github.com/pandas-dev/pandas) | BSD-3-Clause | Tabelas do Excel |
| [olefile](https://github.com/decalage2/olefile) | BSD-2-Clause | E-mails do Outlook (.msg) |
| [markdownify](https://github.com/matthewwithanm/python-markdownify) | MIT | HTML para Markdown |
| [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) | MIT | HTML |

## OCR e áudio

| Componente | Licença | Uso |
|---|---|---|
| [PyWinRT](https://github.com/pywinrt/pywinrt) (`winrt-*`) | MIT | Acesso ao OCR nativo do Windows |
| [SpeechRecognition](https://github.com/Uberi/speech_recognition) | BSD-3-Clause | Transcrição de áudio |
| [pydub](https://github.com/jiaaro/pydub) | MIT | Conversão de formatos de áudio (com ffmpeg) |
| **FLAC** (`flac-win32.exe`, incluído no SpeechRecognition) | **GPL-2.0** | Compactar o áudio antes de enviá-lo para transcrição |

### Sobre o FLAC (GPL-2.0)

O programa de linha de comando `flac` é um executável separado, chamado pelo SpeechRecognition apenas no momento de transcrever um áudio. Ele é distribuído sob a GNU General Public License versão 2; o texto completo está em [`licenses/FLAC-GPL-2.0.txt`](licenses/FLAC-GPL-2.0.txt). O código-fonte do FLAC está disponível em <https://xiph.org/flac/> e <https://github.com/xiph/flac>. A licença do FLAC não se estende ao restante do Conversor Markdown.

## Serviços externos

- **OCR:** feito pelo Windows (`Windows.Media.Ocr`), no próprio computador. Nenhuma imagem sai da máquina.
- **Transcrição de áudio:** quando ligada pelo usuário, o áudio é enviado à API de reconhecimento de fala do Google, sujeita aos termos do Google.

## Empacotamento

O executável é gerado com o [PyInstaller](https://pyinstaller.org) (GPL-2.0 com exceção que permite distribuir programas gerados com ele sob qualquer licença).
