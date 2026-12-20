from pathlib import Path

import os
import cv2
import numpy as np
from flask import current_app, has_app_context


def detect_faces(image_path):
    """Return only detections made by the bundled OpenCV frontal-face classifier."""
    if not Path(image_path).is_file():
        return 0, [], None

    img = cv2.imread(str(image_path))
    if img is None:
        return 0, [], None

    model_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    model = cv2.CascadeClassifier(str(model_path))
    if model.empty():
        raise RuntimeError("The OpenCV portrait classifier is missing.")
    gray = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    detected = model.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    faces = sorted([list(map(int, box)) for box in detected],
                   key=lambda box: box[2] * box[3], reverse=True)
    if not faces:
        return 0, [], None

    x, y, width, height = faces[0]
    return len(faces), faces, img[y:y + height, x:x + width]


def compute_face_similarity(doc_face_crop, pres_face_crop):
    """
    Computes local face similarity indicator using normalized multi-channel color histograms
    and Grayscale feature cosine correlation.
    Returns similarity score (0.0 to 100.0%).
    """
    if doc_face_crop is None or pres_face_crop is None:
        return 0.0

    try:
        f1 = cv2.resize(doc_face_crop, (120, 120))
        f2 = cv2.resize(pres_face_crop, (120, 120))

        # 1. Color Histogram Correlation in HSV space
        hsv1 = cv2.cvtColor(f1, cv2.COLOR_BGR2HSV)
        hsv2 = cv2.cvtColor(f2, cv2.COLOR_BGR2HSV)
        hist1 = cv2.calcHist([hsv1], [0, 1], None, [30, 32], [0, 180, 0, 256])
        hist2 = cv2.calcHist([hsv2], [0, 1], None, [30, 32], [0, 180, 0, 256])
        cv2.normalize(hist1, hist1, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        cv2.normalize(hist2, hist2, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        color_sim = cv2.compareHist(hist1, hist2, cv2.HISTCMP_CORREL)
        color_score = max(0.0, min(1.0, (color_sim + 1.0) / 2.0))

        # 2. Grayscale Structural Correlation
        g1 = cv2.cvtColor(f1, cv2.COLOR_BGR2GRAY)
        g2 = cv2.cvtColor(f2, cv2.COLOR_BGR2GRAY)
        g1_norm = (g1.astype(float) - np.mean(g1)) / (np.std(g1) + 1e-5)
        g2_norm = (g2.astype(float) - np.mean(g2)) / (np.std(g2) + 1e-5)
        struct_sim = float(np.mean(g1_norm * g2_norm))
        struct_score = max(0.0, min(1.0, (struct_sim + 1.0) / 2.0))

        combined = (0.45 * color_score) + (0.55 * struct_score)
        final_pct = round(combined * 100.0, 1)
        return max(0.0, min(100.0, final_pct))
    except Exception:
        return 50.0


def process_face_screening(doc_image_path, presented_image_path=None):
    """
    Module 4: Face Detection and Comparison Workflow.
    Evaluates document face presence and optional presented/live face similarity.
    """
    doc_count, doc_faces, doc_crop = detect_faces(doc_image_path)
    face_detected = (doc_count > 0)
    face_coords_str = None

    if face_detected and len(doc_faces) > 0:
        fx, fy, fw, fh = doc_faces[0]
        face_coords_str = f"{fx},{fy},{fw},{fh}"

    if has_app_context() and not current_app.config['DEMO_MODE']:
        message = f"Detected {doc_count} potential portrait(s) on the scan."
        if presented_image_path:
            presented_count, _, _ = detect_faces(presented_image_path)
            message += f" Detected {presented_count} in the comparison photo."
        return {
            'face_detected': face_detected,
            'face_count': doc_count,
            'document_face_coords': face_coords_str if doc_count == 1 else None,
            'similarity_score': None,
            'status': 'MANUAL COMPARISON',
            'message': message + " Review the original images manually."
        }

    if not presented_image_path or not os.path.exists(presented_image_path):
        if face_detected:
            status = 'UNABLE TO COMPARE'
            msg = f"Document portrait detected ({doc_count} face located). No presented comparison image uploaded."
            score = 0.0
        else:
            status = 'UNABLE TO COMPARE'
            msg = "No clear portrait face detected on document."
            score = 0.0

        return {
            'face_detected': face_detected,
            'face_count': doc_count,
            'document_face_coords': face_coords_str,
            'similarity_score': score,
            'status': status,
            'message': msg,
            'doc_face_crop': doc_crop,
            'pres_face_crop': None
        }

    pres_count, pres_faces, pres_crop = detect_faces(presented_image_path)

    if not face_detected:
        return {
            'face_detected': False,
            'face_count': 0,
            'document_face_coords': None,
            'similarity_score': 0.0,
            'status': 'UNABLE TO COMPARE',
            'message': 'Unable to compare: No portrait face detected on the document image.',
            'doc_face_crop': None,
            'pres_face_crop': pres_crop
        }

    if pres_count == 0:
        return {
            'face_detected': True,
            'face_count': doc_count,
            'document_face_coords': face_coords_str,
            'similarity_score': 0.0,
            'status': 'UNABLE TO COMPARE',
            'message': 'Unable to compare: No face detected in the presented live photo.',
            'doc_face_crop': doc_crop,
            'pres_face_crop': None
        }

    similarity = compute_face_similarity(doc_crop, pres_crop)

    if similarity >= 75.0:
        status = 'STRONG SIMILARITY'
        msg = f"Strong visual similarity indicator ({similarity}%). Face similarity indicator — manual verification required."
    elif similarity >= 50.0:
        status = 'MODERATE SIMILARITY'
        msg = f"Moderate visual similarity indicator ({similarity}%). Face similarity indicator — manual verification required."
    else:
        status = 'LOW SIMILARITY'
        msg = f"Low visual similarity indicator ({similarity}%). Significant facial feature divergence detected — manual review required."

    return {
        'face_detected': True,
        'face_count': doc_count,
        'document_face_coords': face_coords_str,
        'similarity_score': similarity,
        'status': status,
        'message': msg,
        'doc_face_crop': doc_crop,
        'pres_face_crop': pres_crop
    }
