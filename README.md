# StructDoc

[![CI](https://github.com/LucasCoutoDuarte/pepiline-extracao/actions/workflows/ci.yml/badge.svg)](https://github.com/LucasCoutoDuarte/pepiline-extracao/actions/workflows/ci.yml)

O StructDoc lê **notas fiscais, contratos e laudos técnicos** em PDF ou imagem, transforma o
conteúdo em dados organizados e aponta o que não fecha: somas erradas, datas incoerentes, CPF ou
CNPJ inválido e medições fora do limite.

Você envia o arquivo pelo navegador, confere os campos extraídos ao lado das inconsistências e
exporta tudo em CSV ou JSON.

![Auditoria de uma nota fiscal: o valor total aparece destacado em vermelho, ao lado da explicação do erro](docs/screenshots/auditoria-nota-fiscal.png)

## Sumário

- [Por que este projeto importa](#por-que-este-projeto-importa)
- [Como ele ajuda no dia a dia](#como-ele-ajuda-no-dia-a-dia)
- [O que ele faz](#o-que-ele-faz)
- [Telas](#telas)
- [Como baixar e usar](#como-baixar-e-usar)
- [Como configurar o LLM](#como-configurar-o-llm)
- [Como funciona](#como-funciona)
- [Ferramentas usadas e por quê](#ferramentas-usadas-e-por-quê)
- [Regras de inconsistência](#regras-de-inconsistência)
- [API](#api)
- [Privacidade e segurança](#privacidade-e-segurança)
- [Limitações](#limitações)
- [Desenvolvimento e testes](#desenvolvimento-e-testes)
- [Problemas comuns](#problemas-comuns)
- [Licença](#licença)
- [Autor](#autor)

## Por que este projeto importa

Boa parte da informação de uma empresa chega em documentos feitos para serem lidos por pessoas.
Para usar esses dados em uma planilha ou em um sistema, alguém precisa abrir cada arquivo, digitar
os valores e conferir se fazem sentido. É um trabalho repetitivo, e um zero a mais ou uma data
trocada passa despercebido com facilidade.

Modelos de linguagem (LLMs) leem bem esses documentos, mas trazem outro risco: podem devolver dados
fora do formato, inventar um valor ou "corrigir" um erro que deveria ser apontado.

O StructDoc divide a tarefa para reduzir esse risco:

- **O LLM só transcreve.** Ele preenche um formulário de campos fixos e é instruído a deixar em
  branco o que não encontrar e a manter os valores como estão no documento.
- **O formato é conferido.** Uma resposta fora do schema é recusada, e o modelo recebe a lista de
  erros para corrigir.
- **Código comum faz a auditoria.** Somas, datas e dígitos verificadores são checados em Python. A
  mesma extração sempre gera o mesmo resultado, com o motivo escrito em português.

## Como ele ajuda no dia a dia

| Se você... | O StructDoc ajuda a... |
| --- | --- |
| cuida do financeiro ou das compras | descobrir, antes de pagar, a nota cujo total não bate com os itens |
| trabalha com contabilidade | passar os dados das notas para uma planilha sem digitar campo por campo |
| administra contratos | reunir partes, vigência, valor e obrigações, e notar datas incoerentes |
| trabalha com qualidade, laboratório ou manutenção | ver parâmetros fora do limite que a conclusão do laudo não cita |
| é autônomo ou tem um pequeno negócio | guardar os dados dos documentos em um lugar com busca |
| desenvolve software | partir de um exemplo completo de extração com LLM, validação, banco, testes e interface |

Um exemplo que acompanha o projeto: a nota fictícia tem R$ 7.180,00 em itens e R$ 359,00 de
impostos, mas o total impresso é R$ 7.639,00. O StructDoc responde:

> Soma dos itens + impostos = 7.539,00, mas o total informado é 7.639,00.

Ele é um apoio à conferência e não substitui a análise de um contador, advogado ou responsável
técnico.

## O que ele faz

- Recebe PDF, PNG e JPG por clique ou arrastando o arquivo.
- Identifica o tipo do documento ou aceita a sua escolha.
- Lê o texto de PDFs digitais e envia páginas escaneadas como imagem a um modelo com visão.
- Mostra as inconsistências ao lado dos campos e destaca o valor com problema.
- Salva os resultados, com filtros por tipo e status e busca que ignora acentos.
- Exporta os documentos filtrados em CSV ou JSON.
- Reconhece um arquivo já enviado e evita o registro duplicado.
- Permite trocar de IA e testar a conexão pela interface.
- Traz 3 documentos fictícios que funcionam sem chave de API.

## Telas

Capturas do aplicativo em execução com os 3 exemplos fictícios, no modo offline (sem LLM). A imagem
no topo da página mostra a nota fiscal com erro de soma.

### Contrato com data inconsistente

O término da vigência é anterior ao início, e o campo aparece destacado.

![Auditoria do contrato, com a data de término destacada](docs/screenshots/auditoria-contrato.png)

### Laudo técnico válido

Os parâmetros são comparados com os limites, e nenhuma inconsistência é encontrada.

![Auditoria do laudo técnico, com a tabela de parâmetros](docs/screenshots/auditoria-laudo.png)

### JSON validado

Os dados extraídos podem ser copiados para usar em outro sistema.

![Aba com o JSON validado e o botão para copiar](docs/screenshots/json-validado.png)

### Consulta e exportação

Os documentos salvos ficam em uma tabela com busca, filtros e exportação.

![Tabela com os três documentos salvos](docs/screenshots/documentos.png)

Com um filtro aplicado, a exportação em CSV ou JSON inclui só os documentos listados.

![Tabela filtrada pelos documentos com erros](docs/screenshots/documentos-filtrados.png)

### No celular

<img src="docs/screenshots/celular.png" alt="Auditoria do contrato em uma tela de celular" width="300">

## Como baixar e usar

O caminho mais simples usa o Docker, que instala e conecta banco, API e interface.

### 1. Instale os pré-requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows e macOS) ou Docker
  Engine com o plugin Compose 2.24 ou mais recente (Linux).
- [Git](https://git-scm.com/downloads), opcional.

### 2. Baixe o projeto

```bash
git clone https://github.com/LucasCoutoDuarte/pepiline-extracao.git
cd pepiline-extracao
```

Sem o Git, clique em **Code > Download ZIP** no topo desta página, extraia o arquivo e abra um
terminal na pasta.

### 3. Crie o arquivo de configuração

Linux e macOS:

```bash
cp .env.example backend/.env
```

Windows (PowerShell):

```powershell
Copy-Item .env.example backend/.env
```

Abra `backend/.env` e troque `troque-esta-senha` por uma senha sua nas **duas** linhas em que ela
aparece. Use só letras e números, porque a senha faz parte de um endereço de conexão.

### 4. Inicie

```bash
docker compose up --build
```

A primeira execução demora mais, pois baixa as imagens. Depois, abra:

- **Interface:** http://localhost:8080
- **Documentação interativa da API:** http://localhost:8000/docs

### 5. Experimente

1. Clique em **Carregar 3 exemplos**. Isso funciona sem LLM: os dados dos exemplos já vêm prontos, e
   o sistema executa a validação e a gravação no banco.
2. Alterne entre os documentos e veja as inconsistências.
3. Abra **Documentos** para buscar, filtrar e exportar.
4. Para enviar os seus arquivos, [configure um LLM](#como-configurar-o-llm).

Para parar, use `docker compose down`. Os dados continuam salvos. Para apagá-los também, use
`docker compose down -v`.

## Como configurar o LLM

Escolha entre uma API na nuvem, com opções gratuitas, e um modelo no seu computador:

| Provedor | Onde o documento é processado | Custo | `LLM_PROVIDER` |
| --- | --- | --- | --- |
| [NVIDIA NIM / Nemotron](docs/LLM_SETUP.md#1-nvidia-nim-nemotron) | nuvem | grátis para prototipagem | `nvidia_nim` |
| [Groq](docs/LLM_SETUP.md#2-groq) | nuvem | plano gratuito com limites | `groq` |
| [OpenRouter](docs/LLM_SETUP.md#3-openrouter) | nuvem | grátis nos modelos `:free` | `openrouter` |
| OpenAI | nuvem | pago | `openai` |
| [Ollama](docs/LLM_SETUP.md#4-ollama) | seu computador | grátis | `ollama` |
| [LM Studio](docs/LLM_SETUP.md#5-lm-studio) | seu computador | grátis | `lm_studio` |
| [Outra API compatível](docs/LLM_SETUP.md#outra-api-compatível) | depende | depende | `custom` |

**Pela interface:** clique em **Configurar IA**, escolha o provedor, cole a chave se ele exigir e use
**Testar Conexão**. A chave fica só na aba do navegador.

**Pelo servidor:** descomente um bloco em `backend/.env` e execute `docker compose up -d`.

O **[guia de configuração](docs/LLM_SETUP.md)** mostra como obter cada chave gratuita, instalar os
modelos locais e resolver os erros mais comuns.

Imagens e PDFs escaneados exigem um modelo com visão. A qualidade da extração varia conforme o modelo,
então confira os resultados antes de confiar neles.

## Como funciona

```mermaid
flowchart LR
    A[Upload<br/>PDF, PNG, JPG] --> B[Extração<br/>PyMuPDF ou imagem base64]
    B --> C[Structured Outputs<br/>LLM + Pydantic]
    C -->|"JSON fora do schema:<br/>até 2 retries"| C
    C --> D[Motor de inconsistências<br/>Python puro]
    D --> E[(PostgreSQL)]
    E --> F[Consulta e auditoria<br/>React]
    E --> G[Exportação<br/>CSV, JSON]
```

1. **Upload:** confere extensão, tipo, assinatura e tamanho do arquivo.
2. **Extração:** lê o texto por página ou converte a página escaneada em imagem.
3. **LLM:** classifica o documento, se necessário, e preenche o schema. Uma resposta inválida volta
   ao modelo com os erros, em até 2 novas tentativas. Se o provedor não aceita Structured Outputs, o
   JSON é extraído do texto e validado da mesma forma.
4. **Validação:** aplica as regras e define o status: válido, com avisos ou com erros.
5. **Banco:** grava o documento, os itens e as inconsistências em tabelas relacionadas.
6. **Consulta:** a interface e a API leem os dados salvos.

| Pasta | Conteúdo |
| --- | --- |
| `backend/app/services/` | Etapas do pipeline: `extractor`, `llm_parser`, `validator`, `pipeline`, `exporter` e `samples` |
| `backend/app/schemas/` | Schemas enviados ao LLM (`documents.py`) e respostas da API (`api.py`) |
| `backend/app/models/` | Tabelas do banco |
| `backend/app/routes/` | Rotas HTTP |
| `backend/alembic/` | Migrations |
| `backend/tests/` | Testes automatizados |
| `frontend/src/` | Interface |
| `sample_docs/` | PDFs de demonstração e o script que os gera |
| `docs/` | [Guia de configuração da IA](docs/LLM_SETUP.md) e telas deste README |

## Ferramentas usadas e por quê

### Backend

| Ferramenta | Papel no projeto | Por que foi usada |
| --- | --- | --- |
| [Python](https://www.python.org) 3.11+ | Linguagem do backend | Tem bibliotecas maduras para documentos e LLMs |
| [FastAPI](https://fastapi.tiangolo.com) | Rotas da API | Valida as entradas e gera a documentação interativa |
| [Uvicorn](https://uvicorn.dev) | Servidor web | Executa a aplicação FastAPI |
| [Pydantic v2](https://docs.pydantic.dev) | Schemas dos documentos | O mesmo schema orienta o LLM e confere a resposta |
| [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) | Configuração | Lê senhas e chaves do ambiente, fora do código |
| [OpenAI SDK](https://github.com/openai/openai-python) | Comunicação com o LLM | Funciona na nuvem e em servidores locais compatíveis |
| [PyMuPDF](https://pymupdf.readthedocs.io) | PDFs | Extrai texto, converte páginas em imagem e gera os exemplos |
| [Pillow](https://python-pillow.org) | Imagens | Confere, gira e reduz fotos antes do envio |
| [python-multipart](https://github.com/Kludex/python-multipart) | Upload | Permite que o FastAPI receba arquivos |

### Banco de dados

| Ferramenta | Papel no projeto | Por que foi usada |
| --- | --- | --- |
| [PostgreSQL 16](https://www.postgresql.org) | Armazenamento | Une tabelas relacionais e JSON no mesmo banco |
| [SQLAlchemy 2](https://www.sqlalchemy.org) | Acesso ao banco | Monta consultas seguras a partir de classes Python |
| [Alembic](https://alembic.sqlalchemy.org) | Migrations | Versiona a estrutura do banco |
| [Psycopg 3](https://www.psycopg.org) | Driver | Conecta o Python ao PostgreSQL |

### Frontend

| Ferramenta | Papel no projeto | Por que foi usada |
| --- | --- | --- |
| [React](https://react.dev) | Interface | Divide a tela em componentes |
| [TypeScript](https://www.typescriptlang.org) | Linguagem | Aponta erros de tipo antes da execução |
| [Vite](https://vite.dev) | Desenvolvimento e build | Atualiza a tela rapidamente e gera os arquivos finais |
| [Tailwind CSS](https://tailwindcss.com) | Estilos | Mantém o visual consistente junto do componente |
| [Lucide](https://lucide.dev) | Ícones | Oferece ícones simples em um só estilo |

### Qualidade e infraestrutura

| Ferramenta | Papel no projeto | Por que foi usada |
| --- | --- | --- |
| [Pytest](https://docs.pytest.org) | Testes | Cobre schemas, retry, regras, rotas e exportação |
| [HTTPX](https://www.python-httpx.org) | Testes das rotas | É usado pelo cliente de testes do FastAPI |
| [Docker](https://www.docker.com) e Compose | Execução | Sobe banco, API e interface com um comando |
| [Nginx](https://nginx.org) | Servidor da interface | Entrega os arquivos e encaminha `/api` ao backend |
| [GitHub Actions](https://docs.github.com/actions) | Integração contínua | Testa o código e sobe a aplicação a cada push |

## Regras de inconsistência

| Documento | Código | Severidade |
| --- | --- | --- |
| Nota fiscal | `ITEM_TOTAL_MISMATCH`: quantidade × preço ≠ total do item (tolerância 0,02) | erro |
| Nota fiscal | `TOTAL_AMOUNT_MISMATCH`: itens + impostos ≠ total (tolerância 0,02) | erro |
| Nota fiscal | `FUTURE_ISSUE_DATE`: emissão no futuro | erro |
| Nota fiscal | `INVALID_TAX_ID`: formato ou dígito verificador de CPF/CNPJ, inclusive alfanumérico | aviso |
| Contrato | `END_DATE_BEFORE_START_DATE`: término anterior ao início | erro |
| Contrato | `NON_POSITIVE_TOTAL_VALUE`: valor total ≤ 0 | erro |
| Contrato | `INSUFFICIENT_PARTIES`: menos de 2 partes identificadas | erro |
| Laudo | `MISSING_REQUIRED_FIELD`: código, responsável ou conclusão vazios | erro |
| Laudo | `OUT_OF_LIMIT_NOT_MENTIONED`: parâmetro fora do limite e não citado na conclusão | aviso |

Limites como `máx. 5,0`, `6,0 a 9,0` e `220 ± 5` são comparados numericamente. Os demais, como
"Ausente", usam a situação escrita no laudo.

## API

Base: `/api/v1`

| Método e rota | Função |
| --- | --- |
| `POST /documents/extract` | Envia `file` e `doc_type` (`auto`, `invoice`, `contract`, `technical_report`) |
| `POST /documents/load-samples` | Processa os 3 exemplos; repetir não duplica |
| `GET /documents` | Lista com `page`, `page_size`, `doc_type`, `status`, `date_from`, `date_to`, `q` |
| `GET /documents/{id}` | Detalhe com JSON, itens e inconsistências |
| `DELETE /documents/{id}` | Exclui o documento |
| `GET /documents/export` | `format=csv` ou `json`, com os mesmos filtros; o CSV é separado por `;` |
| `GET /providers` | Provedores disponíveis e o ativo no servidor |
| `POST /providers/test` | Testa `provider`, `base_url` e `model` e mede a latência |
| `GET /health` | Conexão com o banco e configuração do LLM |

`date_from` e `date_to` filtram pela data de processamento, em UTC. Exemplo de envio:

```bash
curl -F "file=@nota.pdf;type=application/pdf" -F "doc_type=auto" \
  http://localhost:8000/api/v1/documents/extract
```

`/documents/extract` aceita também `provider`, `base_url` e `model`, e a chave no cabeçalho
`X-LLM-API-Key`. Eles valem só para aquela requisição.

| Código | Significado |
| --- | --- |
| `401` | O provedor de LLM exige uma chave ou recusou a informada |
| `403` | Gravação ou exclusão pedida por outro site aberto no navegador |
| `409` | O arquivo já foi processado; a resposta traz o `document_id` |
| `413` e `415` | Arquivo grande demais ou de tipo não aceito |
| `422` | Arquivo ilegível, parâmetro inválido ou modelo sem suporte a imagem |
| `429` | Limite de uso do provedor atingido; `retry_after` traz a espera em segundos, se informada |
| `502` | O LLM recusou a requisição ou não produziu um JSON válido |
| `503` | LLM ou banco de dados indisponível |

## Privacidade e segurança

- O arquivo original não é armazenado. Ficam no banco os dados extraídos, o nome e o hash do arquivo.
- Com um provedor na nuvem, o conteúdo do documento **é enviado a ele**. Para documentos sigilosos,
  prefira um LLM local.
- Senhas e chaves do servidor ficam em `backend/.env`, que o Git ignora.
- A chave digitada em **Configurar IA** fica no `sessionStorage` do navegador e segue em um cabeçalho.
  O servidor não a grava no banco, em arquivos nem em logs.
- A chave do servidor nunca é enviada a uma Base URL informada na requisição.
- O backend acessa a Base URL informada na interface, inclusive endereços da rede interna.
- A API recusa gravações pedidas por outros sites abertos no navegador e só atende em `localhost` e
  `127.0.0.1`.
- No CSV, textos que uma planilha leria como fórmula recebem um apóstrofo (`'`).
- Não há login. O Compose publica as portas apenas para o seu computador (`127.0.0.1`). Não exponha
  o sistema à internet sem acrescentar autenticação.

## Limitações

- O LLM pode errar a transcrição, e as regras só enxergam o que foi extraído. Confira valores
  importantes no documento original.
- Descontos e fretes não têm campo no schema, então uma nota que os use aparece com total divergente.
- CPF/CNPJ, datas e valor de contrato ausentes não geram inconsistência: só os presentes são
  conferidos.
- O sistema não consulta a SEFAZ nem a Receita Federal e não confirma a autenticidade do documento.
- Por padrão, cada arquivo pode ter até 10 MB e 5 páginas escaneadas. Ajuste em `backend/.env`.

## Desenvolvimento e testes

### Backend (Python 3.11+)

A partir da pasta `backend/`:

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

Os testes usam SQLite em memória e um LLM simulado, sem serviços externos. Para rodá-los no
PostgreSQL, como faz o CI, defina `TEST_DATABASE_URL` com um banco **descartável**: as tabelas dele
são apagadas.

Para iniciar a API fora do Docker, troque `db` por `localhost` em `DATABASE_URL` e rode:

```bash
docker compose up -d db
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend (Node 22.12+)

A partir da pasta `frontend/`, com a API em `localhost:8000`:

```bash
npm install
npm run dev
npm run build
```

### PDFs de demonstração

A partir da raiz, com o ambiente virtual ativo:

```bash
python sample_docs/generate_samples.py
```

## Problemas comuns

| Sintoma | O que fazer |
| --- | --- |
| O banco não inicia e pede uma senha | Crie `backend/.env`, conforme o passo 3 |
| O backend não autentica no banco | A senha deve ser igual nas duas linhas. Ela só vale na criação do banco: para trocá-la depois, apague os dados com `docker compose down -v` |
| "LLM não configurado" ao enviar um arquivo | Escolha um provedor em **Configurar IA** ou em `backend/.env` |
| Erro de chave, limite, conexão ou modelo | Veja as [mensagens de erro](docs/LLM_SETUP.md#mensagens-de-erro) |
| Porta em uso | Altere o primeiro número da porta em `docker-compose.yml`, ex.: `127.0.0.1:8081:80` |

Encontrou outro problema ou tem uma sugestão? Abra uma
[issue](https://github.com/LucasCoutoDuarte/pepiline-extracao/issues).

## Licença

Distribuído sob a [licença MIT](LICENSE): você pode usar, modificar e redistribuir o projeto,
inclusive comercialmente, desde que mantenha o aviso de autoria. O software é fornecido sem garantia.

As dependências têm licenças próprias. A do PyMuPDF é AGPL-3.0 ou comercial: verifique os termos
dela antes de distribuir o sistema ou oferecê-lo como serviço em um produto de código fechado.

## Autor

Desenvolvido por [Lucas Couto Duarte](https://github.com/LucasCoutoDuarte).
