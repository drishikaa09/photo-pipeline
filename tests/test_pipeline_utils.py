import json

from pipeline_utils import build_event, person_from_path


def test_person_from_path():
    assert person_from_path("sample/Adrien_Brody/Adrien_Brody_0001.jpg") == "Adrien_Brody"


def test_build_event_roundtrip():
    event = json.loads(build_event("sample/A/a.jpg"))
    assert event == {"image_path": "sample/A/a.jpg"}