import os
from config import Config
from services.forensics_service import execute_forensics_pipeline, analyze_metadata
from services.demo_generator import generate_all_demo_scenarios


def test_metadata_analysis():
    generate_all_demo_scenarios()
    sample_file = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
    res = analyze_metadata(sample_file)
    assert res['check_name'] == 'Metadata & EXIF Forensics'
    assert res['status'] in ['PASS', 'INFO', 'WARNING']


def test_forensics_pipeline_execution():
    generate_all_demo_scenarios()
    sample_file = os.path.join(Config.DEMO_DATA_FOLDER, 'demo_scenario_1_normal.png')
    results = execute_forensics_pipeline(sample_file, 'Passport')
    assert len(results) >= 5
    check_names = [r['check_name'] for r in results]
    assert 'Image Quality & Resolution' in check_names
    assert 'Compression Analysis (ELA)' in check_names
