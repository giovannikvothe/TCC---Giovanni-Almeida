# Separação de credenciais institucionais e de acesso Wi-Fi

Código, texto e registros de ensaio do Trabalho de Conclusão de Curso "Separação de credenciais institucionais e de acesso Wi-Fi: prova de conceito com tokens temporários" (Ciência da Computação, UFJF, 2026).

O projeto investiga como tirar a senha institucional do acesso à rede sem fio de uma universidade. Um aplicativo Android gera um token válido por dez minutos; um validador integrado ao FreeRADIUS confere o token e impede sua reutilização.

> **Protótipo experimental.** O token é derivado de dados pessoais (nome, CPF e nascimento) e pode ser reproduzido por quem os conheça. Não use em produção. As limitações estão discutidas no capítulo 5 do texto.

## Estrutura

| Pasta | Conteúdo |
| --- | --- |
| `app/` | Aplicativo Expo/React Native: formulário, armazenamento protegido e geração do token |
| `server/` | Validador Python, esquema MariaDB e configuração do FreeRADIUS |
| `test-vectors/` | Entradas fictícias e tokens esperados, compartilhados entre JavaScript e Python |
| `scripts/network_lab/` | Montagem e roteiro do laboratório (MariaDB, FreeRADIUS e EAP-TTLS em Debian) |
| `scripts/android_lab/` | Compilação do APK e coleta de evidências no aparelho |
| `setup-windows/` | Assistente gráfico para preparar o laboratório em Windows com WSL |
| `docs/TCC___UFJF___Giovanni_Almeida___202465035C/` | Fonte LaTeX do texto |
| `docs/evidencias/` | Registros dos ensaios citados no texto, organizados por data |
| `docs/fixtures/` | Cadastros fictícios usados nos ensaios |

## Testes automatizados

Aplicativo (Node.js 22 ou mais recente):

```bash
cd app
npm ci
npm test
```

Validador (Python 3.10 ou mais recente):

```bash
cd server
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt   # no Windows: .venv\Scripts\python.exe
.venv/bin/python -m unittest discover
```

Os testes Python também executam o módulo JavaScript do aplicativo quando o Node.js está disponível.

## Laboratório de integração

O roteiro de quinze cenários usa MariaDB e FreeRADIUS reais em loopback. Requer uma instalação Debian dedicada, com root e systemd; os cenários param o banco e alteram permissões do usuário de laboratório, portanto não execute em servidor compartilhado.

```bash
apt-get install -y mariadb-server freeradius freeradius-utils python3-venv eapoltest openssl nodejs
python3 scripts/network_lab/setup.py "$(pwd)"
/opt/wifi-token/server/.venv/bin/python /opt/wifi-token/scripts/network_lab/run.py
```

## Texto

O texto usa a classe de monografia da UFJF e precisa de XeLaTeX:

```bash
cd docs/TCC___UFJF___Giovanni_Almeida___202465035C
xelatex modelo && bibtex modelo && xelatex modelo && xelatex modelo
```

`python scripts/check_thesis.py docs/TCC___UFJF___Giovanni_Almeida___202465035C/modelo.tex` confere citações, rótulos, figuras e a existência das pastas de evidência citadas.

## Evidências

Cada pasta em `docs/evidencias/` corresponde a uma rodada de ensaios e traz um manifesto SHA-256. Os dados usados são fictícios. Alguns arquivos foram editados para a publicação; veja `docs/evidencias/LEIA-ME-PUBLICACAO.txt`.

## Licença

O código deste repositório é distribuído sob a licença MIT (arquivo `LICENSE`). A classe LaTeX em `docs/TCC___UFJF___Giovanni_Almeida___202465035C/` é o modelo de monografia da UFJF e mantém a licença própria, incluída naquela pasta.

