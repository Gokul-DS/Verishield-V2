import os
from config import Config
from services.face_service import process_face_screening, detect_faces


def test_face_detection():
    sample_file = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
    count, faces, crop = detect_faces(sample_file)
    # The synthetic image has a generated head/face
    assert isinstance(count, int)


def test_face_screening_flow():
    doc_path = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
    pres_path = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_presented_face.png')
    res = process_face_screening(doc_path, pres_path)
    assert 'status' in res
    assert 'similarity_score' in res
    assert isinstance(res['similarity_score'], float)
