import logging
from fastapi import APIRouter, HTTPException
from fastapi import UploadFile,File
import os
import tempfile
from fastapi.concurrency import run_in_threadpool
from groq import (
    APIConnectionError,
    AuthenticationError,
    BadRequestError,
    GroqError,
    RateLimitError,
)
from app.services.speech_to_text import transcribe_audio

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/transcribe")
async def transcribe(file:UploadFile = File(...)):
    suffix = os.path.splitext(file.filename or "")[1] or ".webm"
    #save audio in a temp file
    #idea of temp file is to later delete it rather than keeping random audio in storage
    with tempfile.NamedTemporaryFile(
        delete=False,
        suffix=suffix
    ) as temp_file:

        temp_file.write(await file.read())
        temp_path = temp_file.name

    try:
        # transcription
        text = await run_in_threadpool(
            transcribe_audio,
            temp_path
        )

        return {
          "text": text,
    }

    except BadRequestError:
        raise HTTPException(
            status_code=400,
            detail="Could not transcribe this audio. The file may be empty or unsupported."
        )
    except RateLimitError:
        raise HTTPException(
            status_code=429,
            detail="Transcription is rate limited right now. Please wait a moment and try again."
        )
    except AuthenticationError:
        logger.exception("Groq rejected the API key")
        raise HTTPException(
            status_code=502,
            detail="The transcription service rejected the API key. Check GROQ_API_KEY on the server."
        )
    except APIConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Could not reach the transcription service. Please try again."
        )
    except GroqError:
        logger.exception("Groq transcription failed")
        raise HTTPException(
            status_code=502,
            detail="Transcription failed. Please try again."
        )

    finally:
        os.remove(temp_path)
