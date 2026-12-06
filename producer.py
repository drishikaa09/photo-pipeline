import json
from pathlib import Path

from confluent_kafka import Producer

root = Path("data/lfw_home/lfw_funneled")
people = [p for p in sorted(root.iterdir())
          if p.is_dir() and len(list(p.glob("*.jpg"))) >= 10][:3]
paths = [str(img) for p in people for img in sorted(p.glob("*.jpg"))[:10]]

producer = Producer({"bootstrap.servers": "localhost:19092"})
for path in paths:
    producer.produce("image-uploaded", json.dumps({"image_path": path}).encode())
producer.flush()
print("sent", len(paths), "events")