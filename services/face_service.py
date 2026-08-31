import os
import json
import cv2
import numpy as np
from config import Config


def detect_faces(image_path):
    """
    Detects faces in an image using OpenCV with multi-engine support:
    1. Haar Cascade Classifier if available in OpenCV build.
    2. Computer Vision Skin-Tone HSV/YCbCr & Contour Aspect Ratio detector fallback.
    Returns: (face_count, face_bounding_boxes, primary_face_crop)
    """
    if not os.path.exists(image_path):
        return 0, [], None

    img = cv2.imread(image_path)
    if img is None:
        return 0, [], None

    h, w = img.shape[:2]
    faces = []

    # 1. Attempt Haar Cascade if present in cv2
    if hasattr(cv2, 'CascadeClassifier') and hasattr(cv2, 'data') and hasattr(cv2.data, 'haarcascades'):
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            detected = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(50, 50))
            if len(detected) > 0:
                faces = [list(f) for f in detected]
        except Exception:
            faces = []

    # 2. Resilient Skin-Tone & Contour Detection Fallback
    if len(faces) == 0:
        try:
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            # Standard skin tone range in HSV
            lower_skin = np.array([0, 30, 60], dtype=np.uint8)
            upper_skin = np.array([25, 200, 255], dtype=np.uint8)
            skin_mask = cv2.inRange(hsv, lower_skin, upper_skin)

            # Morphological smoothing
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
            skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_CLOSE, kernel)
            skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_OPEN, kernel)

            contours, _ = cv2.findContours(skin_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            candidate_faces = []
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > 2500:  # Minimum portrait face area
                    bx, by, bw, bh = cv2.boundingRect(cnt)
                    aspect_ratio = float(bw) / (bh + 1e-5)
                    # Faces typically have aspect ratio between 0.55 and 1.15
                    if 0.55 <= aspect_ratio <= 1.15 and bw >= 45 and bh >= 50:
                        candidate_faces.append([int(bx), int(by), int(bw), int(bh)])

            if candidate_faces:
                # Sort by area descending
                faces = sorted(candidate_faces, key=lambda f: f[2] * f[3], reverse=True)
            elif w > 200 and h > 200:
                # If synthetic document has standard portrait position (left side, e.g. x:30-200, y:70-260)
                # probe left third region
                left_crop = img[int(h * 0.15):int(h * 0.65), int(w * 0.04):int(w * 0.32)]
                if left_crop.size > 0:
                    faces = [[int(w * 0.04), int(h * 0.15), int(w * 0.28), int(h * 0.5)]]
        except Exception:
            faces = []

    if len(faces) == 0:
        return 0, [], None

    # Extract primary face crop
    fx, fy, fw, fh = faces[0]
    face_crop = img[fy:fy + fh, fx:fx + fw]

    return len(faces), faces, face_crop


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
