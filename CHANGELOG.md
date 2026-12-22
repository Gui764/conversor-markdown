# Histórico de mudanças

Todas as mudanças relevantes deste projeto ficam registradas aqui.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e o projeto usa [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

## [1.1.0] - 2026-12-22

### Adicionado

- **OCR de PDF digitalizado:** as páginas sem texto selecionável (provas escaneadas, fotos de documentos) são desenhadas a 300 dpi e passam pelo OCR do Windows, sem internet. Num PDF todo digitalizado, cada página ganha uma seção `## Página N`; num PDF misto, as páginas lidas por OCR vêm no fim, em "Páginas digitalizadas". Texto impresso sai bem; letra de mão e fórmulas, não.
- Linhas lado a lado na folha (o título da questão e a pontuação, os números de uma matriz) viram uma linha só no `.md`.

### Corrigido

- Um PDF todo digitalizado não gera mais um `.md` vazio: com o OCR desligado, aparece um erro explicando que é preciso ligá-lo.

## [1.0.1] - 2026-12-21

Correções da revisão de código. Recomendada para todos: corrige uma falha de privacidade.

### Segurança

- **Privacidade:** com "Transcrever áudio" desligado, um áudio dentro de um `.zip` ou com a extensão trocada (por exemplo, um `.wav` renomeado para `.dat`) podia ser enviado ao Google pelo MarkItDown. Agora o conversor de áudio do MarkItDown fica desativado e qualquer envio fora da transcrição autorizada é bloqueado.

### Adicionado

- Botão **Cancelar**: durante a conversão, o botão Converter vira Cancelar; o arquivo atual termina e os restantes voltam para a fila.
- Erros inesperados aparecem numa janela e ficam registrados em `%APPDATA%\ConversorMarkdown\erros.log`.
- Aviso ao fechar o programa durante uma conversão.

### Corrigido

- A pré-visualização não trava mais com arquivos de linhas muito longas: mostra só os primeiros 200 KB e não colore linhas enormes.
- A transcrição tem limite de 60 segundos de espera; uma rede travada não prende mais o programa.
- Arquivos binários com extensão de texto (por exemplo, um áudio renomeado para `.txt`) dão erro claro em vez de gerar um `.md` com lixo.
- Um `config.json` com valores inválidos não impede mais o programa de abrir; o arquivo é salvo de forma atômica.
- O `.md` é gravado de forma atômica: nunca fica pela metade e nunca sobrescreve outro arquivo, mesmo com duas janelas abertas.
- Limite de tamanho por arquivo (300 MB; 25 MB para áudio), com mensagem clara.
- Pastas grandes são lidas em segundo plano, sem congelar a janela; `desktop.ini`, `Thumbs.db`, temporários do Office (`~$...`) e arquivos ocultos ficam de fora.
- "Abrir" mostra o arquivo no Explorer quando o Windows não tem programa para `.md`.
- "Abrir pasta dos convertidos" não aponta mais para arquivos removidos da lista.

## [1.0.0] - 2026-12-21

Primeira versão pública.

### Adicionado

- Conversão para Markdown de PDF, Word, Excel (.xlsx e .xls), PowerPoint, HTML, CSV, JSON, XML, TXT, EPUB, e-mails do Outlook (.msg), notebooks Jupyter e arquivos .zip, usando o MarkItDown da Microsoft.
- OCR de imagens offline, com o OCR nativo do Windows em português.
- Transcrição de áudio opcional (.wav, .flac, .aiff; .mp3 e .m4a com ffmpeg), desligada por padrão.
- Arrastar e soltar arquivos e pastas na janela ou no ícone do executável.
- Lista de espera: os arquivos entram como "Na fila" e só são convertidos ao clicar em Converter; botões Remover (ou tecla Delete) e Limpar lista.
- Lista com o status de cada arquivo, barra de progresso e resumo da conversão.
- Pré-visualização do Markdown com destaque de títulos, links e tabelas, e botões Copiar e Abrir.
- Botão "Abrir pasta dos convertidos", que abre o Explorer com o arquivo selecionado.
- Opção de salvar em uma pasta de saída, recriando as subpastas.
- Tema Sistema, Claro ou Escuro; no modo Sistema, acompanha o Windows em tempo real.
- Configurações salvas entre usos.
- Ícone próprio e informações de versão no executável.

### Segurança e privacidade

- Arquivos de áudio e vídeo não são enviados a nenhum serviço com a transcrição desligada.
- O programa nunca sobrescreve arquivos existentes.
- Os diálogos de escolha nunca abrem na pasta de onde o programa foi iniciado; na primeira vez, abrem em Documentos.

[Não lançado]: ../../compare/v1.1.0...HEAD
[1.1.0]: ../../compare/v1.0.1...v1.1.0
[1.0.1]: ../../compare/v1.0.0...v1.0.1
[1.0.0]: ../../releases/tag/v1.0.0
