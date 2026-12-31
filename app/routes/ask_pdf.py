import logging
from fastapi import APIRouter
from groq import (
    APIConnectionError,
    AuthenticationError,
    GroqError,
    RateLimitError,
)
from app.services.pdf_parser import PdfParser
from app.db.db import database
from app.models.schemas import AskPdf
from app.rag.cache import load_document
from app.rag.citations import extract_citations, strip_citations
from app.rag.embeddings import create_embedding
from app.rag import semantic_cache
from fastapi import HTTPException
from app.rag.retriever import build_retreiver
from app.core.prompts import structured_prompt
from app.services.llm import ask_llm

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/ask-pdf")
async def ask_pdf(data: AskPdf):
    conversation_id = data.conversation_id
    question = data.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    active_document_id = database.get_active_document_id(conversation_id)
    if active_document_id is None:
        raise HTTPException(
            status_code=400,
            detail="No document is attached to this conversation. Upload a PDF first."
        )
    active_document = database.get_document(active_document_id)
    if active_document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )
    try:
        doc = load_document(active_document_id)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Document data is missing. Please upload the PDF again."
        )
    question_embedding = create_embedding(question)
    history = database.get_history(conversation_id)

    if not history:
        cached = semantic_cache.lookup(active_document_id, question_embedding)
        if cached is not None:
            database.store_history(
                conversation_id,
                active_document_id,
                question,
                cached["answer"],
                cached["sources"],
            )
            return {
                "question": question,
                "answer": cached["answer"],
                "filename": active_document["filename"],
                "pages": active_document["pages"],
                "sources": cached["sources"],
                "characters": cached["characters"],
            }

    retriever= build_retreiver(active_document_id,doc)
    retreived_chunks = retriever.retrieve(question_embedding)
    history_text = strip_citations(database.format_history(history))
    prompt = structured_prompt(history_text,retreived_chunks,question)
    try:
        answer = ask_llm(prompt)
    except RateLimitError:
        raise HTTPException(
            status_code=429,
            detail="The language model is rate limited right now. Please wait a moment and try again."
        )
    except AuthenticationError:
        logger.exception("Groq rejected the API key")
        raise HTTPException(
            status_code=502,
            detail="The language model rejected the API key. Check GROQ_API_KEY on the server."
        )
    except APIConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Could not reach the language model. Please try again."
        )
    except GroqError:
        logger.exception("Groq request failed")
        raise HTTPException(
            status_code=502,
            detail="The language model request failed. Please try again."
        )
    sources = extract_citations(answer, retreived_chunks)
    database.store_history(conversation_id,active_document_id,question,answer,sources)
    if not history:
        semantic_cache.store(
            active_document_id,
            question,
            question_embedding,
            answer,
            sources,
            characters=len(retreived_chunks),
        )
    return {
    "question": question,
    "answer": answer,
    "filename": active_document["filename"],
    "pages": active_document["pages"],
    "sources": sources,
    "characters" : len(retreived_chunks)
}