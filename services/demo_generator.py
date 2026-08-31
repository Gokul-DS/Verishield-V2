import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from config import Config


def create_synthetic_face_image(width=160, height=180, bg_color=(220, 225, 235), skin_color=(230, 190, 160)):
    """Draws a clean synthetic portrait face for document simulation."""
    img = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Head oval
    head_box = (30, 25, width - 30, height - 35)
    draw.ellipse(head_box, fill=skin_color, outline=(140, 100, 80), width=2)

    # Hair
    draw.arc((28, 15, width - 28, 90), start=180, end=360, fill=(50, 35, 25), width=18)

    # Eyes
    eye_y = 70
    draw.ellipse((50, eye_y, 65, eye_y + 12), fill=(255, 255, 255), outline=(40, 40, 40), width=1)
    draw.ellipse((55, eye_y + 2, 61, eye_y + 10), fill=(40, 60, 80))

    draw.ellipse((width - 65, eye_y, width - 50, eye_y + 12), fill=(255, 255, 255), outline=(40, 40, 40), width=1)
    draw.ellipse((width - 61, eye_y + 2, width - 55, eye_y + 10), fill=(40, 60, 80))

    # Nose
    draw.line([(width // 2, 82), (width // 2 - 4, 105), (width // 2 + 6, 105)], fill=(160, 110, 80), width=2)

    # Mouth
    draw.arc((width // 2 - 20, 115, width // 2 + 20, 132), start=10, end=170, fill=(160, 60, 60), width=3)

    # Shoulders / Collar
    draw.chord((10, height - 35, width - 10, height + 40), start=180, end=360, fill=(35, 60, 110))

    return img


def generate_all_demo_scenarios():
    """Generates 5 realistic synthetic document images for hackathon demonstrations."""
    os.makedirs(Config.DEMO_DATA_FOLDER, exist_ok=True)

    scenarios = [
        {
            'filename': 'demo_scenario_1_normal.png',
            'doc_type': 'Passport',
            'title': 'REPUBLIC OF UTOPIA - PASSPORT',
            'name': 'ALEX MORGAN',
            'doc_num': 'L89201145',
            'dob': '1992-05-14',
            'expiry': '2032-05-13',
            'nationality': 'UTOPIAN',
            'gender': 'M',
            'mrz_num': 'L89201145',
            'tamper': False,
            'label': 'Scenario 1: Standard Normal Passport (Low Risk)'
        },
        {
            'filename': 'demo_scenario_2_expired.png',
            'doc_type': 'Visa',
            'title': 'ENTRY VISA - REPUBLIC OF UTOPIA',
            'name': 'JORDAN SMITH',
            'doc_num': 'V90823411',
            'dob': '1988-11-20',
            'expiry': '2021-08-10',  # Expired
            'nationality': 'SAMPLELAND',
            'gender': 'F',
            'mrz_num': 'V90823411',
            'tamper': False,
            'label': 'Scenario 2: Expired Travel Document (Medium Risk)'
        },
        {
            'filename': 'demo_scenario_3_mismatch.png',
            'doc_type': 'Passport',
            'title': 'REPUBLIC OF UTOPIA - PASSPORT',
            'name': 'TAYLOR REED',
            'doc_num': 'P55443322',
            'dob': '1995-02-18',
            'expiry': '2030-02-17',
            'nationality': 'UTOPIAN',
            'gender': 'M',
            'mrz_num': 'P99887711',  # Intentional MRZ mismatch
            'tamper': False,
            'label': 'Scenario 3: OCR vs MRZ Number Mismatch (Medium Risk)'
        },
        {
            'filename': 'demo_scenario_4_tampered.png',
            'doc_type': 'National ID',
            'title': 'NATIONAL IDENTITY CARD - DEMO STATE',
            'name': 'CASEY CHEN',
            'doc_num': 'ID44882200',
            'dob': '2001-09-30',
            'expiry': '2035-09-29',
            'nationality': 'DEMOSTATE',
            'gender': 'F',
            'mrz_num': 'ID44882200',
            'tamper': True,  # High variance artifact patch
            'label': 'Scenario 4: Tampered Image / ELA Anomaly (High Risk)'
        },
        {
            'filename': 'demo_scenario_5_watchlist.png',
            'doc_type': 'Passport',
            'title': 'REPUBLIC OF UTOPIA - PASSPORT',
            'name': 'DEMO SUSPECT ALPHA',
            'doc_num': 'WL99887766',  # In watchlist
            'dob': '1984-07-12',
            'expiry': '2029-07-11',
            'nationality': 'UTOPIA',
            'gender': 'M',
            'mrz_num': 'WL99887766',
            'tamper': False,
            'label': 'Scenario 5: Demo Watchlist Flagged Entity (High Risk)'
        }
    ]

    # Generate synthetic face crop
    face_img = create_synthetic_face_image(140, 160)
    pres_face_path = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_presented_face.png')
    face_img.save(pres_face_path)

    created_paths = {}

    for sc in scenarios:
        doc_w, doc_h = 750, 480
        doc_img = Image.new('RGB', (doc_w, doc_h), (248, 250, 252))
        draw = ImageDraw.Draw(doc_img)

        # Background security pattern lines
        for y in range(0, doc_h, 15):
            draw.line([(0, y), (doc_w, y)], fill=(235, 240, 248), width=1)

        # Outer Document Border
        draw.rectangle([8, 8, doc_w - 8, doc_h - 8], outline=(100, 116, 139), width=2)
        # Header banner
        draw.rectangle([12, 12, doc_w - 12, 60], fill=(30, 41, 59))
        draw.text((25, 22), sc['title'], fill=(255, 255, 255))
        draw.text((doc_w - 180, 24), "SPECIMEN ONLY", fill=(239, 68, 68))

        # Paste Portrait Photo
        doc_img.paste(face_img, (35, 80))
        draw.rectangle([34, 79, 35 + 140 + 1, 80 + 160 + 1], outline=(71, 85, 105), width=2)

        # Document Text Fields
        tx = 210
        fields_y = [
            ("DOCUMENT TYPE", sc['doc_type'].upper()),
            ("DOCUMENT NUMBER", sc['doc_num']),
            ("FULL NAME", sc['name']),
            ("NATIONALITY", sc['nationality']),
            ("DATE OF BIRTH", sc['dob']),
            ("GENDER", "MALE" if sc['gender'] == 'M' else "FEMALE"),
            ("DATE OF EXPIRY", sc['expiry']),
        ]

        y_offset = 80
        for label, val in fields_y:
            draw.text((tx, y_offset), f"{label}:", fill=(100, 116, 139))
            draw.text((tx + 170, y_offset), val, fill=(15, 23, 42))
            y_offset += 24

        # MRZ Zone at Bottom
        draw.rectangle([12, doc_h - 90, doc_w - 12, doc_h - 12], fill=(241, 245, 249), outline=(203, 213, 225), width=1)
        name_mrz = sc['name'].replace(' ', '<')
        mrz_l1 = f"P<UTO<<{name_mrz}<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<"[:44]
        dob_clean = sc['dob'].replace('-', '')[2:]
        exp_clean = sc['expiry'].replace('-', '')[2:]
        mrz_num_clean = sc['mrz_num']
        mrz_l2 = f"{mrz_num_clean:<9}4UTO{dob_clean}1{sc['gender']}{exp_clean}8<<<<<<<<<<<<<<02"[:44]

        draw.text((40, doc_h - 75), mrz_l1, fill=(15, 23, 42))
        draw.text((40, doc_h - 45), mrz_l2, fill=(15, 23, 42))

        # Tampering Artifact Simulation (Scenario 4)
        if sc['tamper']:
            # Inject a localized high-variance patch over date of birth area
            tamper_box = [tx + 160, 80 + (4 * 24) - 4, tx + 310, 80 + (5 * 24)]
            draw.rectangle(tamper_box, fill=(255, 230, 230), outline=(220, 38, 38), width=1)
            draw.text((tx + 170, 80 + (4 * 24)), "1975-01-01 (MOD)", fill=(185, 28, 28))

        target_file = os.path.join(Config.DEMO_DATA_FOLDER, sc['filename'])
        doc_img.save(target_file)
        created_paths[sc['filename']] = target_file

    return created_paths
