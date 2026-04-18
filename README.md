# Desafio MBA Engenharia de Software com IA - Full Cycle

Pipeline RAG que ingere um PDF em um banco Postgres com `pgvector` e responde perguntas estritamente a partir do conteúdo recuperado.

## Pré-requisitos

- Docker + Docker Compose, **ou** Python 3.12+ com `pip`
- Uma chave de API de um provedor (OpenAI ou Google) — ou nenhuma, se usar HuggingFace local pros embeddings
- Uma chave de LLM de chat (Google Gemini ou OpenAI) pra rodar `search`/`chat`

## Configuração

1. Copie o arquivo de exemplo e preencha as variáveis:

   ```bash
   cp .env.example .env
   ```

2. Edite `.env` de acordo com o provedor de embeddings escolhido.

   **OpenAI (padrão):**

   ```ini
   EMBEDDING_PROVIDER=openai
   OPENAI_API_KEY=sk-...
   OPENAI_EMBEDDING_MODEL=text-embedding-3-small

   # Use o hostname `postgres` ao rodar via Docker; `localhost` ao rodar local.
   DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/rag
   PG_VECTOR_COLLECTION_NAME=rag_docs
   PDF_PATH=document.pdf
   ```

   **Google Gemini:**

   ```ini
   EMBEDDING_PROVIDER=google
   GOOGLE_API_KEY=...
   GOOGLE_EMBEDDING_MODEL=models/gemini-embedding-001

   DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/rag
   PG_VECTOR_COLLECTION_NAME=rag_docs
   PDF_PATH=document.pdf
   ```

   **HuggingFace (local, sem API key):**

   ```ini
   EMBEDDING_PROVIDER=huggingface
   HF_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

   DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/rag
   PG_VECTOR_COLLECTION_NAME=rag_docs
   PDF_PATH=document.pdf
   ```

   O modelo é baixado do HuggingFace na primeira execução (~90MB) e roda em CPU. Útil quando não há acesso a provedores pagos.

   > **Importante:**
   > - `langchain-postgres` exige o driver `psycopg` (v3). Use `postgresql+psycopg://...`, **não** `postgresql://...`.
   > - O mesmo `EMBEDDING_PROVIDER` **deve** ser usado na ingestão e na busca. Se trocar de provedor, limpe a coleção (`docker compose down -v`) e rode a ingestão de novo — vetores de modelos diferentes não são comparáveis.

## Execução via Docker (recomendado)

O `docker-compose.yml` define o Postgres com `pgvector` e três serviços de aplicação (`ingest`, `search`, `chat`) agrupados no profile `app`.

```bash
# 1. Sobe o Postgres e cria a extensão vector
docker compose up -d postgres bootstrap_vector_ext

# 2. Ingere o PDF (roda uma vez)
docker compose --profile app run --rm ingest

# 3. Busca one-shot (passando a pergunta como argumento)
docker compose --profile app run --rm search "sua pergunta aqui"

# 4. Chat interativo
docker compose --profile app run --rm chat
```

Os serviços `ingest`, `search` e `chat` sobrescrevem `DATABASE_URL` e `PDF_PATH` automaticamente para usar a rede interna do compose (`postgres:5432`) e o PDF copiado para `/app/document.pdf` — você não precisa ajustar o `.env` ao alternar entre execução local e Docker.

Para derrubar tudo:

```bash
docker compose down            # mantém os dados
docker compose down -v         # apaga o volume do Postgres
```

## Execução local (sem Docker para os scripts)

Útil para iterar rapidamente no código Python com o Postgres rodando em container.

```bash
# Sobe apenas o banco
docker compose up -d postgres bootstrap_vector_ext

# Ambiente Python
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Pipeline
python src/ingest.py
python src/chat.py
```

## Variáveis de ambiente

| Variável | Obrigatória | Default | Descrição |
|---|---|---|---|
| `EMBEDDING_PROVIDER` | sim | `openai` | `openai`, `google` ou `huggingface` |
| `CHAT_PROVIDER` | sim | `google` | `google` ou `openai` |
| `DATABASE_URL` | sim | — | URL do Postgres com driver psycopg3. Sobrescrito no Docker |
| `PG_VECTOR_COLLECTION_NAME` | sim | — | Nome da coleção no pgvector |
| `PDF_PATH` | sim (ingest) | — | Caminho pro PDF. Sobrescrito no Docker |
| `OPENAI_API_KEY` | se `openai` | — | Chave da API da OpenAI |
| `OPENAI_EMBEDDING_MODEL` | não | `text-embedding-3-small` | |
| `OPENAI_CHAT_MODEL` | não | `gpt-4o-mini` | |
| `GOOGLE_API_KEY` | se `google` | — | Chave da Gemini API (AI Studio) |
| `GOOGLE_EMBEDDING_MODEL` | não | `models/gemini-embedding-001` | |
| `GOOGLE_CHAT_MODEL` | não | `gemini-2.5-flash-lite` | |
| `HF_EMBEDDING_MODEL` | não | `sentence-transformers/all-MiniLM-L6-v2` | Usado só com `EMBEDDING_PROVIDER=huggingface` |
| `SEARCH_TOP_K` | não | `10` | Quantos chunks o retriever devolve por pergunta |

## Estrutura do projeto

```
.
├── docker-compose.yml       # Postgres+pgvector, bootstrap da extensão, serviços ingest/search/chat
├── Dockerfile               # Imagem Python 3.12 pros serviços de app
├── .dockerignore            # Exclui venv, .env, memory/ etc. do build context
├── .env.example             # Template das variáveis de ambiente
├── .gitignore               # Ignora venv, .env, caches, artefatos
├── requirements.txt         # Dependências pinadas
├── document.pdf             # Corpus default pra ingestão
├── src/
│   ├── providers.py         # Fábricas get_embeddings() e get_chat_llm()
│   ├── ingest.py            # Lê PDF, chunka, embeda, grava no pgvector
│   ├── search.py            # Retriever + PROMPT_TEMPLATE + LLM → search_prompt()
│   └── chat.py              # REPL de CLI que consome search_prompt
└── README.md
```

### Módulos em `src/`

- **`providers.py`** — duas fábricas:
  - `get_embeddings()` → escolhe entre OpenAI, Google Gemini ou HuggingFace local via `EMBEDDING_PROVIDER`.
  - `get_chat_llm()` → escolhe entre Google Gemini ou OpenAI via `CHAT_PROVIDER`.

  Os imports dos SDKs são lazy (dentro do branch) — você não precisa ter todos instalados, só os do provider ativo.

- **`ingest.py`** — carrega o PDF em `PDF_PATH` com `PyPDFLoader`, divide com `RecursiveCharacterTextSplitter` (1000/150), gera embeddings via `get_embeddings()` e grava na coleção `PG_VECTOR_COLLECTION_NAME`. Roda uma vez.

- **`search.py`** — expõe `search_prompt(question=None)`. Com `question`, retorna a resposta direto; sem `question`, retorna um callable `answer(q)` reutilizável (evita reconectar no pgvector a cada pergunta). O `PROMPT_TEMPLATE` em português impõe "responda só pelo contexto" e tem uma fallback string fixa que **não deve ser alterada** (é avaliada no desafio).

- **`chat.py`** — REPL simples: pega o callable de `search_prompt()` e loopa lendo perguntas do stdin até `sair`/`exit`/`quit`/EOF.
