<p align="center">
  <img src="assets/icone.png" width="96" alt="Ícone do Conversor Markdown">
</p>

<h1 align="center">Conversor Markdown</h1>

<p align="center">
  Converta PDF, Word, Excel, PowerPoint, páginas web, imagens e áudios em Markdown, no Windows, com um clique.
</p>

<p align="center">
  <a href="https://github.com/Gui764/conversor-markdown/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Gui764/conversor-markdown/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-blue">
  <img alt="Windows 10 e 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB">
  <img alt="Feito com Claude Code" src="https://img.shields.io/badge/feito%20com-Claude%20Code-D97757">
  <img alt="Usa Microsoft MarkItDown" src="https://img.shields.io/badge/usa-Microsoft%20MarkItDown-5E5E5E">
</p>

> [!NOTE]
> Este projeto foi **desenvolvido com o [Claude Code](https://claude.com/claude-code)**, o assistente de programação da Anthropic, e faz a conversão com o **[MarkItDown](https://github.com/microsoft/markitdown), da Microsoft**. O Conversor Markdown é um projeto independente: não é um produto oficial da Microsoft nem da Anthropic.

<p align="center">
  <img src="docs/imagens/tela-escuro.png" width="820" alt="Tela do Conversor Markdown no modo escuro, com a lista de arquivos convertidos e a pré-visualização">
</p>

## Recursos

- **Arraste e solte** arquivos ou pastas inteiras na janela ou no ícone do programa.
- **Lista de espera:** monte a lista, remova o que não quiser e só então clique em **Converter**.
- **Pré-visualização** do Markdown gerado, com botões para copiar e abrir.
- **Lista com o status** de cada arquivo e barra de progresso.
- **OCR offline**: lê o texto de imagens e de PDFs digitalizados (provas escaneadas, fotos de documentos) com o OCR do próprio Windows, em português.
- **Transcrição de áudio** opcional (.wav, .flac, .aiff).
- **Pasta de saída** à escolha, mantendo as subpastas.
- **Tema claro, escuro ou igual ao do Windows**, que muda junto com o sistema.
- **Nunca sobrescreve** arquivos: se o `.md` já existir, o novo recebe outro nome.
- **Lembra as configurações** entre um uso e outro.
- **Um único `.exe`**, sem instalação.

## Download

1. Abra a página de [**Releases**](../../releases/latest) e baixe o `ConversorMarkdown-vX.Y.Z-windows.zip`.
2. Extraia o `.zip` e abra o `ConversorMarkdown.exe`.

> [!TIP]
> Na primeira vez, o Windows SmartScreen pode avisar que o programa é de um "editor desconhecido", porque o executável não tem assinatura digital paga. Clique em **Mais informações → Executar assim mesmo**. O código está todo aqui, e o `.exe` de cada release é gerado automaticamente pelo GitHub Actions a partir dele.

### Versão light

Quer algo menor e mais rápido? O [**Conversor Markdown Light**](https://github.com/Gui764/conversor-markdown-light) é uma versão reescrita em C#: um `.exe` de ~51 MB que abre em menos de 1 segundo. Converte os formatos principais (Word, Excel, PowerPoint, PDF, inclusive digitalizado, HTML, CSV, JSON, XML e imagens com OCR), mas não áudio, `.epub`, `.zip`, `.msg`, `.xls` e `.ipynb`.

## Como usar

1. Arraste arquivos ou pastas para a área **"Arraste arquivos ou pastas aqui"**, ou clique em **Adicionar arquivos** ou **Adicionar pasta**. Eles entram na lista como **Na fila**.
2. Se quiser, tire arquivos com **Remover** (ou a tecla Delete) ou recomece com **Limpar lista**.
3. Clique em **Converter**. Acompanhe na lista e clique em um arquivo para ver o Markdown na pré-visualização.
4. Use **Abrir pasta dos convertidos** para ir direto aos arquivos `.md`.

O guia completo, com todas as opções e soluções para problemas comuns, está em [`docs/GUIA.md`](docs/GUIA.md).

## Formatos suportados

| Tipo | Extensões |
|---|---|
| Documentos | `.pdf`, `.docx`, `.pptx`, `.epub` |
| Planilhas e dados | `.xlsx`, `.xls`, `.csv`, `.json`, `.xml` |
| Web e texto | `.html`, `.htm`, `.txt`, `.ipynb` |
| E-mail e pacotes | `.msg` (Outlook), `.zip` (converte cada arquivo de dentro) |
| Imagens (OCR) | `.png`, `.jpg`, `.jpeg`, `.bmp`, `.gif`, `.tif`, `.tiff` e páginas de PDF digitalizado |
| Áudio (transcrição) | `.wav`, `.flac`, `.aiff`; `.mp3` e `.m4a` com o [ffmpeg](https://ffmpeg.org) instalado |

## Privacidade

| Recurso | Onde é processado |
|---|---|
| Conversão de documentos | No seu computador |
| OCR de imagens | No seu computador, pelo Windows |
| Transcrição de áudio | **Na internet**: o áudio é enviado ao serviço de reconhecimento de fala do Google. Fica **desligada por padrão** e, desligada, nenhum áudio sai do computador |

As configurações ficam em `%APPDATA%\ConversorMarkdown\config.json`.

## Rodar a partir do código

Requisitos: Windows 10 ou 11 e [Python 3.12](https://www.python.org/downloads/).

```powershell
git clone <url-deste-repositório>
cd conversor-markdown
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m conversor_markdown          # abre o programa
```

### Testes e qualidade

```powershell
python -m pytest        # testes automáticos
python -m ruff check .  # análise de código
```

### Gerar o executável

```powershell
pyinstaller --noconfirm ConversorMarkdown.spec
```

O resultado fica em `dist\ConversorMarkdown.exe`. Ao publicar uma tag `vX.Y.Z` no GitHub, o workflow [`release.yml`](.github/workflows/release.yml) gera o executável e cria a release automaticamente.

## Estrutura do projeto

```
├── src/conversor_markdown/
│   ├── __init__.py        # versão
│   ├── __main__.py        # ponto de entrada
│   ├── app.py             # interface (CustomTkinter)
│   └── motor.py           # conversão, OCR, áudio e configurações
├── tests/                 # testes automáticos (pytest)
├── assets/                # ícone
├── docs/                  # guia de uso e imagens
├── .github/               # CI, releases, modelos de issue e PR
├── ConversorMarkdown.spec # receita do executável (PyInstaller)
├── requirements.txt       # dependências do programa
└── requirements-dev.txt   # dependências de desenvolvimento
```

## Contribuindo

Sugestões e correções são bem-vindas. Leia o [guia de contribuição](CONTRIBUTING.md) e o [código de conduta](CODE_OF_CONDUCT.md). Para falhas de segurança, siga a [política de segurança](SECURITY.md).

## Créditos

- Desenvolvido por **Guilherme**, com o **[Claude Code](https://claude.com/claude-code)** (Anthropic).
- Conversão feita pelo **[MarkItDown](https://github.com/microsoft/markitdown)**, da **Microsoft** (licença MIT).
- Interface com [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) e [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2); OCR pelo Windows via [PyWinRT](https://github.com/pywinrt/pywinrt); transcrição com [SpeechRecognition](https://github.com/Uberi/speech_recognition).
- Lista completa de componentes e licenças: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Licença

Distribuído sob a [licença MIT](LICENSE). © 2026 Guilherme.
