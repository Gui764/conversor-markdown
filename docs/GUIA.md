# Guia do Conversor Markdown

## O que o programa faz

O Conversor Markdown transforma documentos, planilhas, apresentações, páginas web, imagens e áudios em arquivos de texto Markdown (`.md`). Ele usa o [MarkItDown](https://github.com/microsoft/markitdown), da Microsoft, e roda direto no Windows, sem instalação: é um único arquivo, o `ConversorMarkdown.exe`.

O programa nunca apaga nem sobrescreve nada. Se já existir um `.md` com o mesmo nome, o novo recebe a extensão original no nome, por exemplo `dados (csv).md`.

## Como converter arquivos

Abra o `ConversorMarkdown.exe` com dois cliques. A primeira abertura leva alguns segundos, porque o programa se descompacta.

A conversão tem duas etapas: primeiro você monta a lista, depois clica em **Converter**. Nada é convertido só por entrar na lista.

**1. Monte a lista** de uma destas quatro formas:

- **Arrastar para a janela:** arraste arquivos ou pastas do Explorer até a área "Arraste arquivos ou pastas aqui". A borda da área fica azul quando o programa está pronto para receber.
- **Adicionar arquivos:** clique no botão azul e selecione um ou vários arquivos (Ctrl ou Shift para selecionar vários).
- **Adicionar pasta:** coloca na lista todos os arquivos da pasta e das subpastas. Arquivos `.md` que já existem ficam de fora.
- **Arrastar para o ícone do .exe:** solte arquivos ou pastas em cima do ícone do programa, no Explorer ou na Área de Trabalho. Ele abre com os arquivos na lista.

Os arquivos entram com o status **Na fila**. Adicionar de novo um arquivo que já está na lista não o duplica.

**2. Ajuste a lista, se quiser:** selecione arquivos e clique em **Remover** (ou aperte Delete), ou use **Limpar lista** para recomeçar. Remover da lista não apaga o arquivo do computador.

**3. Clique em Converter.** O botão mostra quantos arquivos estão na fila, por exemplo "Converter (5)". Arquivos adicionados depois entram na fila e são convertidos no próximo clique.

Durante a conversão, o mesmo botão vira **Cancelar**: o arquivo atual termina e os restantes voltam para a fila. Se você fechar o programa no meio, ele pergunta antes; os arquivos já convertidos ficam salvos.

Os diálogos de escolha abrem na última pasta usada. Na primeira vez, abrem em Documentos.

## A tela do programa

A janela tem as opções à esquerda e os resultados à direita. A divisória entre a lista e a pré-visualização pode ser arrastada para cima ou para baixo.

| Parte | O que mostra ou faz |
| --- | --- |
| Converter, Remover, Limpar lista | Convertem a fila, tiram os arquivos selecionados ou esvaziam a lista |
| Barra de progresso | Quantos arquivos já foram processados, por exemplo `11 / 27` |
| Lista de arquivos | Um arquivo por linha, com o status e o nome do `.md` gerado ou o motivo do erro |
| Resumo | Mostra o total, por exemplo "3 na fila · 22 convertidos · 5 ignorados" |
| Abrir pasta dos convertidos | Abre o Explorer na pasta do `.md` selecionado, com o arquivo já marcado |
| Pré-visualização | Mostra o Markdown do arquivo clicado, com títulos, links e tabelas destacados |
| Copiar | Copia o Markdown inteiro para colar em outro lugar (Ctrl+V) |
| Abrir | Abre o `.md` no programa padrão do Windows. Dois cliques na lista fazem o mesmo |

Os status possíveis são:

- **• Na fila:** aguardando o clique em Converter.
- **✓ Convertido**, **✓ OCR** ou **✓ Transcrito:** o `.md` foi criado.
- **– Ignorado:** o recurso necessário está desligado. Clique na linha para ver qual.
- **✕ Erro:** o arquivo não pôde ser convertido. Clique na linha para ver a mensagem.

## Opções

Todas as opções ficam salvas e valem na próxima vez que o programa abrir.

**Onde salvar**

- **Ao lado do original** (padrão): cada `.md` fica na mesma pasta do arquivo de origem.
- **Em uma pasta:** todos os `.md` vão para a pasta escolhida. Ao converter uma pasta inteira, as subpastas são recriadas dentro dela. Use "Alterar..." para trocar a pasta.

**Recursos extras**

- **Ler texto de imagens (OCR):** ligado por padrão. Usa o OCR do próprio Windows, em português, sem internet. Vale para .png, .jpg, .jpeg, .bmp, .gif, .tif e .tiff, e também para as páginas de PDF que não têm texto selecionável (provas escaneadas, fotos de documentos): cada página é desenhada a 300 dpi e passa pelo OCR. Num PDF todo digitalizado, o .md ganha uma seção `## Página N` por página; num PDF misto, as páginas lidas por OCR vêm no fim, em "Páginas digitalizadas". Desligado, as imagens aparecem como "Ignorado" e um PDF todo digitalizado dá erro explicando que falta ligar o OCR. Texto impresso sai bem; letra de mão e fórmulas, não.
- **Transcrever áudio:** desligado por padrão, porque envia o áudio ao serviço de reconhecimento de fala do Google. Precisa de internet. Aceita .wav, .flac e .aiff; .mp3, .m4a e outros formatos exigem o [ffmpeg](https://ffmpeg.org) instalado. Desligado, os áudios aparecem como "Ignorado" e não saem do computador.

**Tema**

No canto superior direito, escolha **Sistema**, **Claro** ou **Escuro**. Com "Sistema" (padrão), o programa abre no mesmo modo do Windows e acompanha a troca se o Windows mudar de modo com o programa aberto.

As configurações ficam em `%APPDATA%\ConversorMarkdown\config.json`. Apagar esse arquivo volta tudo ao padrão.

## Formatos suportados

| Tipo | Extensões | Como fica o .md |
| --- | --- | --- |
| Word | .docx | Títulos, negrito e tabelas. A primeira linha da tabela aparece abaixo de um cabeçalho vazio |
| PDF | .pdf | Só o texto. Tabelas perdem a estrutura e viram linhas soltas |
| Excel | .xlsx, .xls | Uma tabela por aba, com o nome da aba como título |
| PowerPoint | .pptx | Um bloco por slide, com o título do slide como título |
| Página web | .html, .htm | Títulos, negrito, links e tabelas |
| CSV | .csv | Tabela Markdown |
| JSON, XML, texto | .json, .xml, .txt | O conteúdo copiado como está |
| Livro digital | .epub | Título, autor e idioma no topo, depois os capítulos |
| E-mail do Outlook | .msg | Remetente, destinatário, assunto e o corpo da mensagem |
| Notebook | .ipynb | Células de texto e de código |
| Compactado | .zip | Cada arquivo de dentro convertido, um abaixo do outro |
| Imagens (OCR) | .png, .jpg, .jpeg, .bmp, .gif, .tif, .tiff | O nome da imagem como título e o texto lido |
| Áudio | .wav, .flac, .aiff | O nome do áudio como título e o texto transcrito |
| Áudio com ffmpeg | .mp3, .m4a | Transcrição, se o ffmpeg estiver instalado; senão, um erro pedindo o ffmpeg |

Todos esses formatos foram testados no executável. Arquivos de outros tipos também podem ser enviados; o programa tenta convertê-los como texto.

## Problemas comuns

| Problema | Causa | Solução |
| --- | --- | --- |
| O Windows avisa que o programa é de um "editor desconhecido" | O executável não tem assinatura digital paga | Clique em "Mais informações" e depois em "Executar assim mesmo" |
| O programa demora para abrir | Na abertura, ele descompacta suas bibliotecas (o arquivo tem cerca de 120 MB) | Aguarde alguns segundos; é normal |
| Imagens ou áudios aparecem como "Ignorado" | O recurso correspondente está desligado em "Recursos extras" | Ligue o interruptor e converta de novo |
| Erro em .mp3 ou .m4a pedindo o ffmpeg | Esses formatos precisam do ffmpeg para virar áudio que o programa entende | Converta o áudio para .wav ou instale o ffmpeg |
| Erro "Sem acesso ao serviço de transcrição" | A transcrição usa a internet | Verifique a conexão e tente de novo |
| Transcrição sem sentido | O áudio está em outro idioma; o programa transcreve em português | Use áudios em português |
| Aviso "O OCR do Windows não está disponível" | O idioma configurado não tem OCR instalado no Windows | Instale o pacote de idioma em Configurações do Windows > Hora e idioma. O padrão do programa é pt-BR |
| Imagem convertida com "(nenhum texto encontrado na imagem)" | A imagem não tem texto legível, ou ele é pequeno ou borrado demais | Use uma imagem com o texto mais nítido |
| O .md saiu com outro nome, como `dados (csv).md` | Já existia um .md com o mesmo nome na pasta | Comportamento esperado: o programa nunca sobrescreve arquivos |
| Erro "o conteúdo não é texto" | A extensão não corresponde ao conteúdo (por exemplo, um áudio renomeado para .txt) | Renomeie o arquivo com a extensão certa |
| Erro "arquivo grande demais" | O arquivo passa do limite (300 MB; 25 MB para áudio) | Divida o arquivo em partes menores |
| Pré-visualização "cortada nos primeiros 200 KB" | O .md é grande; a prévia mostra só o começo para não travar | Clique em Abrir para ver o arquivo inteiro |
| Janela de "erro inesperado" | Uma falha interna do programa | Os detalhes ficam em `%APPDATA%\ConversorMarkdown\erros.log`; anexe esse arquivo ao abrir uma issue |
| Texto de PDF sem tabelas | O PDF guarda só o texto e a posição, não a tabela | Se possível, converta o arquivo original (Word ou Excel) |

Para voltar todas as opções ao padrão, feche o programa e apague o arquivo `%APPDATA%\ConversorMarkdown\config.json`.
