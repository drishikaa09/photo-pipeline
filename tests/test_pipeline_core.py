import json

import pytest

from pipeline_core import (
    NonRetriableError,
    build_dead_letter,
    parse_event,
    process_with_retry,
)


def no_sleep(_seconds):
    pass


def test_parse_event_ok():
    assert parse_event(b'{"image_path": "a/b.jpg"}') == "a/b.jpg"


@pytest.mark.parametrize("raw", [b"not json", b"{}", b"[]", b'{"other": 1}'])
def test_parse_event_bad_payload(raw):
    with pytest.raises(NonRetriableError):
        parse_event(raw)


def test_success_stores_once():
    stored = []
    process_with_retry(
        "p.jpg", lambda p: [1.0], lambda p, e: stored.append((p, e)), sleep=no_sleep
    )
    assert stored == [("p.jpg", [1.0])]


def test_transient_store_failure_is_retried():
    calls = {"n": 0}

    def flaky_store(path, emb):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("db down")

    process_with_retry("p.jpg", lambda p: [1.0], flaky_store, sleep=no_sleep)
    assert calls["n"] == 3


def test_gives_up_after_max_attempts():
    calls = {"n": 0}

    def always_fail(path, emb):
        calls["n"] += 1
        raise RuntimeError("db down")

    with pytest.raises(RuntimeError):
        process_with_retry(
            "p.jpg", lambda p: [1.0], always_fail, max_attempts=3, sleep=no_sleep
        )
    assert calls["n"] == 3


def test_non_retriable_embed_error_is_not_retried():
    stored = []

    def no_face(path):
        raise NonRetriableError("no face found")

    with pytest.raises(NonRetriableError):
        process_with_retry(
            "p.jpg", no_face, lambda p, e: stored.append(p), sleep=no_sleep
        )
    assert stored == []


def test_dead_letter_keeps_original_and_reason():
    body = json.loads(build_dead_letter(b'{"image_path": "x.jpg"}', ValueError("boom")))
    assert body["original"] == '{"image_path": "x.jpg"}'
    assert "boom" in body["error"]