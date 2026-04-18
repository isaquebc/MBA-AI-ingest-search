import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter

from providers import get_embeddings

load_dotenv()

PDF_PATH = os.getenv("PDF_PATH")
DATABASE_URL = os.getenv("DATABASE_URL")
COLLECTION_NAME = os.getenv("PG_VECTOR_COLLECTION_NAME")


def ingest_pdf():
    if not PDF_PATH:
        raise RuntimeError("PDF_PATH não configurado no .env")
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL não configurado no .env")
    if not COLLECTION_NAME:
        raise RuntimeError("PG_VECTOR_COLLECTION_NAME não configurado no .env")

    pdf_file = Path(PDF_PATH)
    if not pdf_file.exists():
        raise FileNotFoundError(f"PDF não encontrado: {pdf_file}")

    pages = PyPDFLoader(str(pdf_file)).load()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=150,
        add_start_index=False,
    )
    chunks = splitter.split_documents(pages)

    if not chunks:
        raise RuntimeError("Nenhum chunk gerado a partir do PDF.")

    embeddings = get_embeddings()

    store = PGVector(
        embeddings=embeddings,
        collection_name=COLLECTION_NAME,
        connection=DATABASE_URL,
        use_jsonb=True,
    )
    store.add_documents(chunks)

    print(
        f"Ingeridos {len(chunks)} chunks de '{pdf_file.name}' "
        f"na coleção '{COLLECTION_NAME}'."
    )


if __name__ == "__main__":
    ingest_pdf()
