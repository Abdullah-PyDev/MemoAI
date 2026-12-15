import logging
from fastapi import APIRouter, HTTPException
from fastapi import UploadFile,File
import uuid
from app.services.pdf_parser import PdfParser
from app.rag.cache import save_document
from app.db.db import database
from app.services.pdf_parser import parser
from app.validatefile import validate_pdf

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/upload")
async def upload_pdf(conversation_id:str,file: UploadFile = File(...)):
    
    if database.get_conversation(conversation_id) is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    validate_pdf(file.filename)

    pdf_bytes = await file.read()

    try:
        document = parser.parse_pdf(pdf_bytes)
    except Exception:
        logger.exception("Could not parse uploaded PDF")
        raise HTTPException(
            status_code=400,
            detail="Could not read this PDF. The file may be corrupted or password-protected."
        )
    if not any(block.text.strip() for page in document.pages for block in page.blocks):
        raise HTTPException(
            status_code=400,
            detail="No readable text found in this PDF. Scanned documents need OCR, which is not supported yet."
        )

    text = ""
    
    for page in document.pages:
        for block in page.blocks:
            text += block.text + "\n"
    document_id = str(uuid.uuid4())
    database.set_active_document(conversation_id,document_id)
    database.store_document(
        document_id,
        file.filename,
        len(document.pages),
        text
    )
    save_document(document_id,document)
    return {
        "document_id": document_id
    }