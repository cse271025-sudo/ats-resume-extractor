
import os
import base64
import binascii
from io import BytesIO

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from pypdf import PdfReader
from docx import Document

app = FastAPI(title="ATS Resume Extractor")

MAX_SIZE = 10 * 1024 * 1024
API_KEY = os.environ.get("EXTRACTOR_API_KEY", "")

class ResumeRequest(BaseModel):
    fileName: str
    mimeType: str
    fileSize: int
    fileDataBase64: str

@app.get("/")
def home():
    return {"status": "ATS extractor is running"}

@app.post("/parse")
def parse_resume(
    data: ResumeRequest,
    x_api_key: str = Header(default="")
):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")

    allowed = {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    }

    if data.mimeType not in allowed:
        raise HTTPException(status_code=415, detail="Only PDF and DOCX are supported")

    try:
        content = data.fileDataBase64.split(",")[-1]
        file_bytes = base64.b64decode(content, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="Invalid Base64 file")

    if len(file_bytes) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB")

    if data.fileSize != len(file_bytes):
        raise HTTPException(status_code=400, detail="File size mismatch")

    try:
        if data.mimeType == "application/pdf":
            reader = PdfReader(BytesIO(file_bytes))
            if reader.is_encrypted:
                raise HTTPException(status_code=422, detail="Password-protected PDFs are unsupported")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)

        else:
            document = Document(BytesIO(file_bytes))
            text = "\n".join(p.text for p in document.paragraphs)

        if not text.strip():
            raise HTTPException(
                status_code=422,
                detail="No readable text found. Scanned PDFs need OCR."
            )

        return {"text": text}

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=422, detail="Could not read this document")
