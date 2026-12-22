"""Local PP-OCRv6 text detection and recognition. No document is sent to a provider."""

from functools import lru_cache
from threading import Lock

import cv2

from services.ocr_service import OcrError, parse_document_fields

_inference_lock = Lock()


@lru_cache(maxsize=1)
def _engine():
    from rapidocr import RapidOCR

    return RapidOCR(
        params={
            "Global.log_level": "warning",
            "EngineConfig.onnxruntime.intra_op_num_threads": 2,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        }
    )


def read_scan(path, document_type):
    image = cv2.imread(str(path))
    if image is None:
        raise OcrError("The scan could not be decoded. Export a clear JPG or PNG.")
    # Adjust only the in-memory recognition copy. Preserve geometry and the original.
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    low, high, _, _ = cv2.minMaxLoc(gray)
    if high == low:
        raise OcrError("No readable text detected. Upload a nonblank scan.")
    adjusted = 4 <= high - low < 48 or (high < 90 and high - low >= 4)
    if adjusted:
        gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
        image = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    # Limit the focus calculation to a bounded image size on large uploads.
    stride = max(1, (max(gray.shape) + 1599) // 1600)
    focus = float(cv2.Laplacian(gray[::stride, ::stride], cv2.CV_32F).var())
    low_focus = stride == 1 and focus < 12
    try:
        # The shared pipeline keeps mutable inference settings between calls.
        with _inference_lock:
            result = _engine()(image)
    except Exception as exc:
        raise OcrError(
            "Local OCR failed. Check the model installation and retry.", 503
        ) from exc

    lines = []
    regions = []
    for i, (text, score) in enumerate(
        zip(result.txts or (), result.scores or (), strict=True)
    ):
        if text.strip() and 0 <= score <= 1:
            lines.append((text.strip(), float(score)))
            box = result.boxes[i]
            left, top = box.min(axis=0)
            right, bottom = box.max(axis=0)
            regions.append(
                {
                    "text": text.strip(),
                    "confidence": round(float(score) * 100, 1),
                    "box": [int(left), int(top), int(right - left), int(bottom - top)],
                }
            )
    if not lines:
        raise OcrError("No readable text detected. Check focus, orientation and glare.")

    text = "\n".join(line for line, _ in lines)
    return {
        "ocr_mode": "PP-OCRv6",
        "contrast_adjusted": adjusted,
        "focus_variance": round(focus, 2),
        "low_focus": low_focus,
        "raw_text": text,
        "regions": regions,
        "confidence": round(100 * sum(score for _, score in lines) / len(lines), 1),
        "line_count": len(lines),
        "lowest_confidence": round(100 * min(score for _, score in lines), 1),
        "extracted_fields": parse_document_fields(text, document_type),
    }
