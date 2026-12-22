"""Shared intake for the web form and multipart API."""

from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from flask import current_app
from PIL import Image
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from config import Config
from services.neural_ocr import read_scan
from services.ocr_service import OcrError, extract_text_and_fields


@dataclass
class UploadedScan:
    path: Path
    ocr: dict
    face_path: Path | None


MAX_SCAN_PIXELS = 16_000_000


def _check_size(image):
    if image.width * image.height > MAX_SCAN_PIXELS:
        raise OcrError("Image exceeds 16 megapixels. Export a smaller scan.", 413)


def _save_scan(upload, path):
    """Accept one scan per screening and reject ambiguous PDF selections."""
    if upload.filename.lower().endswith(".pdf"):
        try:
            reader = PdfReader(upload.stream)
            if reader.is_encrypted or len(reader.pages) != 1:
                raise OcrError("Upload a single unencrypted page as a JPG or PNG.")
            images = reader.pages[0].images
            if len(images) != 1:
                raise OcrError(
                    "PDF must contain exactly one scan. Export the page as a PNG."
                )
            image = images[0].image
            if image is not None:
                _check_size(image)
                image.convert("RGB").save(path, format="PNG")
                return
        except (
            PyPdfError,
            OSError,
            ValueError,
            TypeError,
            KeyError,
            Image.DecompressionBombError,
        ) as exc:
            raise OcrError(
                "Unable to read this PDF. Upload the document page as a JPG or PNG."
            ) from exc
        raise OcrError(
            "This PDF has no embedded scan. Upload the document page as a JPG or PNG."
        )

    try:
        with Image.open(upload.stream) as image:
            expected = "PNG" if path.suffix == ".png" else "JPEG"
            if image.format != expected:
                raise OcrError(
                    "Image content and extension differ. Export a new JPG or PNG."
                )
            _check_size(image)
            image.verify()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise OcrError("Unreadable image. Choose a valid JPG or PNG.") from exc
    upload.stream.seek(0)
    upload.save(path)


def prepare_upload(document, candidate, face=None):
    """Finish extraction before creating records. Clean up rejected files."""
    if not document or not document.filename:
        raise OcrError("Choose a document file to begin screening.", 400)
    suffix = Path(document.filename).suffix.lower()
    if suffix.lstrip(".") not in Config.ALLOWED_EXTENSIONS:
        raise OcrError("Choose a JPG, PNG or scanned PDF document.", 400)

    folder = Path(Config.UPLOAD_FOLDER)
    upload_id = uuid4().hex
    path = folder / (upload_id + (".png" if suffix == ".pdf" else suffix))
    face_path = None
    if face and face.filename:
        face_suffix = Path(face.filename).suffix.lower()
        if face_suffix not in {".jpg", ".jpeg", ".png"}:
            raise OcrError("Choose a JPG or PNG for the optional face photo.", 400)
        face_path = folder / f"face_{upload_id}{face_suffix}"

    try:
        _save_scan(document, path)
        if face_path:
            _save_scan(face, face_path)
        if current_app.config["DEMO_MODE"]:
            ocr = extract_text_and_fields(
                str(path), candidate["document_type"], candidate
            )
        else:
            ocr = read_scan(path, candidate["document_type"])
        return UploadedScan(path, ocr, face_path)
    except Exception:
        path.unlink(missing_ok=True)
        if face_path:
            face_path.unlink(missing_ok=True)
        raise
