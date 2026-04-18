import os
import sys

from dotenv import load_dotenv
from langchain_core.prompts import PromptTemplate
from langchain_postgres import PGVector

from providers import get_chat_llm, get_embeddings

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
COLLECTION_NAME = os.getenv("PG_VECTOR_COLLECTION_NAME")
TOP_K = int(os.getenv("SEARCH_TOP_K", "10"))

PROMPT_TEMPLATE = """
CONTEXTO:
{contexto}

REGRAS:
- Responda somente com base no CONTEXTO.
- Se a informação não estiver explicitamente no CONTEXTO, responda:
  "Não tenho informações necessárias para responder sua pergunta."
- Nunca invente ou use conhecimento externo.
- Nunca produza opiniões ou interpretações além do que está escrito.

EXEMPLOS DE PERGUNTAS FORA DO CONTEXTO:
Pergunta: "Qual é a capital da França?"
Resposta: "Não tenho informações necessárias para responder sua pergunta."

Pergunta: "Quantos clientes temos em 2024?"
Resposta: "Não tenho informações necessárias para responder sua pergunta."

Pergunta: "Você acha isso bom ou ruim?"
Resposta: "Não tenho informações necessárias para responder sua pergunta."

PERGUNTA DO USUÁRIO:
{pergunta}

RESPONDA A "PERGUNTA DO USUÁRIO"
"""


def search_prompt(question=None):
    if not DATABASE_URL:
        print("DATABASE_URL não configurado no .env.", file=sys.stderr)
        return None
    if not COLLECTION_NAME:
        print("PG_VECTOR_COLLECTION_NAME não configurado no .env.", file=sys.stderr)
        return None

    store = PGVector(
        embeddings=get_embeddings(),
        collection_name=COLLECTION_NAME,
        connection=DATABASE_URL,
        use_jsonb=True,
    )
    retriever = store.as_retriever(search_kwargs={"k": TOP_K})
    prompt = PromptTemplate.from_template(PROMPT_TEMPLATE)
    llm = get_chat_llm()

    def answer(q: str) -> str:
        docs = retriever.invoke(q)
        contexto = "\n\n".join(d.page_content for d in docs)
        message = prompt.format(contexto=contexto, pergunta=q)
        return llm.invoke(message).content

    if question is not None:
        return answer(question)
    return answer


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Uso: python search.py "sua pergunta"', file=sys.stderr)
        sys.exit(1)
    pergunta = " ".join(sys.argv[1:])
    resultado = search_prompt(pergunta)
    if resultado is None:
        sys.exit(1)
    print(resultado)
