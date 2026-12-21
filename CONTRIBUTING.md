# Como contribuir

Obrigado pelo interesse em melhorar o Conversor Markdown! Este guia explica como relatar problemas, sugerir ideias e enviar código.

## Relatar um problema ou sugerir uma ideia

Abra uma [issue](../../issues/new/choose) usando um dos modelos:

- **Relatar um problema:** diga o que fez, o que esperava e o que aconteceu, com a versão do programa (aparece no topo da janela) e do Windows.
- **Sugerir uma ideia:** descreva o problema que a ideia resolve.

Não anexe arquivos com informações pessoais ou confidenciais. Se o problema acontece com um arquivo específico, tente reproduzi-lo com um arquivo de exemplo.

## Preparar o ambiente

Requisitos: Windows 10 ou 11 e Python 3.12.

```powershell
git clone <url-do-seu-fork>
cd conversor-markdown
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m conversor_markdown
```

## Enviar uma mudança

1. Crie um branch a partir de `main`: `git switch -c minha-melhoria`.
2. Faça a mudança e escreva ou ajuste os testes em `tests/`.
3. Confira antes de enviar:

   ```powershell
   python -m ruff check .
   python -m pytest
   ```

4. Registre a mudança em `CHANGELOG.md`, na seção "Não lançado".
5. Abra um pull request explicando o que mudou e por quê.

## Padrões do código

- Código, comentários, nomes e mensagens em português do Brasil.
- `motor.py` não depende da interface: toda conversão nova entra nele e ganha teste.
- Nada pode sair do computador sem uma opção explícita do usuário, desligada por padrão.
- O programa nunca sobrescreve nem apaga arquivos do usuário.

## Publicar uma versão (mantenedores)

1. Atualize `__version__` em `src/conversor_markdown/__init__.py` e o `CHANGELOG.md`.
2. Faça o commit e crie a tag: `git tag v1.2.3 && git push origin v1.2.3`.
3. O workflow de release gera o `.exe` e publica a release no GitHub.
