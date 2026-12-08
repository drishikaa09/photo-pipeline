import json
import sys
from pathlib import Path

from confluent_kafka import Producer

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 500
paths = [p.as_posix() for p in sorted(Path("sample").rglob("*.jpg"))][:limit]

producer = Producer({"bootstrap.servers": "localhost:19092"})
for path in paths:
    producer.produce("image-uploaded", key=path.encode(), value=json.dumps({"image_path": path}).encode())
producer.flush()
print("sent", len(paths), "events")