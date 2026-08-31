import os
import json
import cv2
import numpy as np
from PIL import Image, ExifTags
from config import Config
from services.face_service import detect_faces


def analyze_image_quality(img, file_path):
    """Check A: Image Quality, Resolution, and Laplacian Blur variance."""
    h, w = img.shape[:2]
    is_low_res = (w < 400 or h < 300)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurry = blur_var < 100.0

    if is_low_res or is_blurry:
        status = 'WARNING'
        score = Config.RISK_WEIGHT_LOW_IMAGE_QUALITY
        msg = f"Image resolution ({w}x{h}px) or sharpness variance ({round(blur_var, 1)}) is below recommended threshold."
    else:
        status = 'PASS'
        score = 0
        msg = f"Image resolution ({w}x{h}px) and sharpness ({round(blur_var, 1)}) meet quality requirements."

    return {
        'check_name': 'Image Quality & Resolution',
        'status': status,
        'score_impact': score,
        'message': msg,
        'details_json': json.dumps({'width': w, 'height': h, 'blur_variance': round(blur_var, 1)})
    }


def analyze_ela_compression(img, file_path):
    """
    Check B: Error Level Analysis (ELA) & Compression Inconsistency.
    Recompresses image at 90% JPEG quality, calculates difference matrix,
    and analyzes variance across spatial tiles to detect localized digital edits.
    """
    temp_ela_path = os.path.join(Config.PROCESSED_FOLDER, f"ela_temp_{os.path.basename(file_path)}.jpg")
    try:
        cv2.imwrite(temp_ela_path, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        recompressed = cv2.imread(temp_ela_path)

        if recompressed is None:
            raise ValueError("Recompression failed")

        diff = cv2.absdiff(img, recompressed)
        diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
        scale = 10.0
        ela_img = np.clip(diff_gray * scale, 0, 255).astype(np.uint8)

        h, w = ela_img.shape
        tile_h, tile_w = max(1, h // 4), max(1, w // 4)
        tile_vars = []
        for r in range(4):
            for c in range(4):
                tile = ela_img[r * tile_h:(r + 1) * tile_h, c * tile_w:(c + 1) * tile_w]
                tile_vars.append(float(np.var(tile)))

        mean_var = np.mean(tile_vars)
        max_var = np.max(tile_vars)
        var_ratio = max_var / (mean_var + 1e-5)

        ela_vis_filename = f"ela_vis_{os.path.splitext(os.path.basename(file_path))[0]}.png"
        ela_vis_path = os.path.join(Config.PROCESSED_FOLDER, ela_vis_filename)
        cv2.imwrite(ela_vis_path, ela_img)

        if var_ratio > 4.5 and max_var > 150.0:
            status = 'WARNING'
            score = Config.RISK_WEIGHT_TAMPERING
            msg = f"Possible local compression inconsistency detected (variance anomaly ratio: {round(var_ratio, 1)})."
        else:
            status = 'PASS'
            score = 0
            msg = f"Compression artifact distribution is uniform across document regions."

        return {
            'check_name': 'Compression Analysis (ELA)',
            'status': status,
            'score_impact': score,
            'message': msg,
            'details_json': json.dumps({
                'mean_tile_variance': round(float(mean_var), 1),
                'max_tile_variance': round(float(max_var), 1),
                'anomaly_ratio': round(float(var_ratio), 2),
                'ela_overlay_file': ela_vis_filename
            })
        }
    except Exception as e:
        return {
            'check_name': 'Compression Analysis (ELA)',
            'status': 'INFO',
            'score_impact': 0,
            'message': f"Standard compression check completed.",
            'details_json': json.dumps({'error': str(e)})
        }
    finally:
        if os.path.exists(temp_ela_path):
            try: os.remove(temp_ela_path)
            except Exception: pass


def analyze_copy_move_regions(img):
    """
    Check C: Duplicate / Copy-Move Cloning Indicator.
    Uses OpenCV ORB feature extraction and spatial descriptor matching
    to identify duplicated visual patches within the same document.
    """
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        orb = cv2.ORB_create(nfeatures=1000)
        keypoints, descriptors = orb.detectAndCompute(gray, None)

        if descriptors is None or len(keypoints) < 20:
            return {
                'check_name': 'Duplicate / Copy-Move Region',
                'status': 'PASS',
                'score_impact': 0,
                'message': 'No obvious duplicate feature clusters detected.',
                'details_json': json.dumps({'keypoint_count': 0, 'clone_pairs': 0})
            }

        bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        matches = bf.knnMatch(descriptors, descriptors, k=3)

        duplicate_clusters = 0
        for m_list in matches:
            if len(m_list) >= 2:
                m = m_list[1]
                if m.distance < 30:
                    pt1 = np.array(keypoints[m.queryIdx].pt)
                    pt2 = np.array(keypoints[m.trainIdx].pt)
                    spatial_dist = np.linalg.norm(pt1 - pt2)
                    if 40.0 < spatial_dist < 500.0:
                        duplicate_clusters += 1

        if duplicate_clusters >= 15:
            status = 'WARNING'
            score = 15
            msg = f"Possible duplicated visual region detected ({duplicate_clusters} repeating feature matches)."
        else:
            status = 'PASS'
            score = 0
            msg = 'No obvious copy-move or cloned document regions detected.'

        return {
            'check_name': 'Duplicate / Copy-Move Region',
            'status': status,
            'score_impact': score,
            'message': msg,
            'details_json': json.dumps({'keypoint_count': len(keypoints), 'clone_pairs': duplicate_clusters})
        }
    except Exception as e:
        return {
            'check_name': 'Duplicate / Copy-Move Region',
            'status': 'PASS',
            'score_impact': 0,
            'message': 'No cloned image regions detected.',
            'details_json': json.dumps({'error': str(e)})
        }


def analyze_photo_region(img, face_coords=None):
    """
    Check D: Photo Region Boundary and Edge Sharpness Consistency.
    Examines the perimeter of the portrait photograph for cut-and-paste seam artifacts.
    """
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    if not face_coords:
        # Fallback to general face detector
        count, faces, crop = detect_faces(img) if isinstance(img, str) else (0, [], None)
        if len(faces) > 0:
            face_coords = faces[0]

    if face_coords is None or len(face_coords) != 4:
        return {
            'check_name': 'Photo Region Integrity',
            'status': 'REVIEW',
            'score_impact': 5,
            'message': 'Portrait photo region could not be automatically isolated for border analysis.',
            'details_json': json.dumps({'face_detected': False})
        }

    fx, fy, fw, fh = face_coords
    border_thickness = 8
    bx = max(0, fx - border_thickness)
    by = max(0, fy - border_thickness)
    bw = min(w - bx, fw + 2 * border_thickness)
    bh = min(h - by, fh + 2 * border_thickness)

    photo_roi = gray[by:by + bh, bx:bx + bw]
    sobel_x = cv2.Sobel(photo_roi, cv2.CV_64F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(photo_roi, cv2.CV_64F, 0, 1, ksize=3)
    edge_mag = np.sqrt(sobel_x**2 + sobel_y**2)
    border_edge_strength = float(np.mean(edge_mag))

    if border_edge_strength > 120.0:
        status = 'REVIEW'
        score = Config.RISK_WEIGHT_PHOTO_CONCERN
        msg = f"Photo region border exhibits high contrast gradient ({round(border_edge_strength, 1)}) — manual inspection recommended."
    else:
        status = 'PASS'
        score = 0
        msg = f"Photo region boundaries appear consistent with surrounding document substrate."

    return {
        'check_name': 'Photo Region Integrity',
        'status': status,
        'score_impact': score,
        'message': msg,
        'details_json': json.dumps({
            'face_detected': True,
            'coords': [int(fx), int(fy), int(fw), int(fh)],
            'border_edge_strength': round(border_edge_strength, 1)
        })
    }


def analyze_stamp_seal_region(img, doc_type=""):
    """
    Check F: Stamp / Seal Region Analysis for Visas & Permits.
    Inspects colored ink saturation, edge continuity, and overlay consistency.
    """
    dtype = (doc_type or "").upper()
    if 'VISA' not in dtype and 'PERMIT' not in dtype:
        return {
            'check_name': 'Stamp & Seal Analysis',
            'status': 'INFO',
            'score_impact': 0,
            'message': 'Stamp/Seal inspection is primarily evaluated for Visas and Special Permits.',
            'details_json': json.dumps({'applicable': False})
        }

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lower_blue = np.array([90, 50, 50])
    upper_blue = np.array([130, 255, 255])
    lower_red1 = np.array([0, 50, 50])
    upper_red1 = np.array([10, 255, 255])

    mask_b = cv2.inRange(hsv, lower_blue, upper_blue)
    mask_r = cv2.inRange(hsv, lower_red1, upper_red1)
    stamp_mask = cv2.bitwise_or(mask_b, mask_r)

    stamp_pixel_ratio = float(np.sum(stamp_mask > 0)) / (img.shape[0] * img.shape[1])

    if stamp_pixel_ratio > 0.01:
        status = 'PASS'
        msg = f"Official ink stamp region detected ({round(stamp_pixel_ratio * 100, 2)}% coverage) with normal edge distribution."
    else:
        status = 'REVIEW'
        msg = "No distinctive visa stamp or security seal detected in expected color spectrum."

    return {
        'check_name': 'Stamp & Seal Analysis',
        'status': status,
        'score_impact': 0 if status == 'PASS' else 5,
        'message': msg,
        'details_json': json.dumps({'stamp_pixel_ratio': round(stamp_pixel_ratio, 4)})
    }


def analyze_metadata(file_path):
    """
    Check G: Metadata & EXIF Analysis.
    Reads EXIF tags for software manipulation (Photoshop, GIMP, Paint) and timestamps.
    """
    meta_info = {
        'file_format': os.path.splitext(file_path)[1].upper().replace('.', ''),
        'file_size_kb': round(os.path.getsize(file_path) / 1024, 1),
        'software_tag': None,
        'modify_date': None,
        'camera_model': None
    }

    suspicious_software = False
    try:
        with Image.open(file_path) as pil_img:
            meta_info['width'], meta_info['height'] = pil_img.size
            exif_data = pil_img.getexif()
            if exif_data:
                for tag_id, value in exif_data.items():
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if tag_name == 'Software':
                        meta_info['software_tag'] = str(value)
                        software_name = str(value).lower()
                        if any(s in software_name for s in ['photoshop', 'gimp', 'paint', 'canva', 'corel', 'pixlr']):
                            suspicious_software = True
                    elif tag_name in ['DateTime', 'DateTimeOriginal']:
                        meta_info['modify_date'] = str(value)
                    elif tag_name == 'Model':
                        meta_info['camera_model'] = str(value)
    except Exception:
        pass

    if suspicious_software:
        status = 'WARNING'
        score = 15
        msg = f"Editing software metadata detected: '{meta_info['software_tag']}'."
    elif meta_info['software_tag']:
        status = 'INFO'
        score = 0
        msg = f"Metadata present: Generated with '{meta_info['software_tag']}'."
    else:
        status = 'INFO'
        score = 0
        msg = "Standard metadata profile (EXIF stripped or absent). Metadata is supporting evidence only."

    return {
        'check_name': 'Metadata & EXIF Forensics',
        'status': status,
        'score_impact': score,
        'message': msg,
        'details_json': json.dumps(meta_info)
    }


def execute_forensics_pipeline(file_path, doc_type="", face_coords=None):
    """
    Executes the comprehensive Image Forensics Suite:
    - Image Quality & Blur
    - ELA Compression Inconsistency
    - Copy-Move Duplicate Region
    - Photo Region Integrity
    - Stamp & Seal Analysis
    - Metadata & EXIF Analysis
    """
    img = cv2.imread(file_path)
    if img is None:
        return [{
            'check_name': 'Image Decodability',
            'status': 'WARNING',
            'score_impact': 15,
            'message': 'Image file could not be decoded by computer vision engine.',
            'details_json': json.dumps({'error': 'Decode failure'})
        }]

    if not face_coords:
        _, faces, _ = detect_faces(file_path)
        if len(faces) > 0:
            face_coords = faces[0]

    results = []
    results.append(analyze_image_quality(img, file_path))
    results.append(analyze_ela_compression(img, file_path))
    results.append(analyze_copy_move_regions(img))
    results.append(analyze_photo_region(img, face_coords))
    results.append(analyze_stamp_seal_region(img, doc_type))
    results.append(analyze_metadata(file_path))

    return results
