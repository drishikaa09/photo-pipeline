import json
import time


class NonRetriableError(Exception):
    """The event can never succeed: bad payload, unreadable image or no face."""


def parse_event(raw):
    try:
        return json.loads(raw)["image_path"]
    except (ValueError, KeyError, TypeError) as e:
        raise NonRetriableError(f"bad event payload: {e}") from e


def process_with_retry(path, embed, store, max_attempts=3, sleep=time.sleep):
    emb = embed(path)  # NonRetriableError propagates immediately
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            store(path, emb)
            return
        except Exception as e:  # noqa: BLE001 - any storage failure is retried
            last_error = e
            if attempt < max_attempts:
                sleep(2**attempt)
    raise last_error


def build_dead_letter(raw, error):
    return json.dumps(
        {
            "original": raw.decode("utf-8", errors="replace"),
            "error": f"{type(error).__name__}: {error}",
        }
    ).encode()