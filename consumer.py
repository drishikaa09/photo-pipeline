import json

from confluent_kafka import Consumer

c = Consumer({
    "bootstrap.servers": "localhost:19092",
    "group.id": "embed-workers",
    "auto.offset.reset": "earliest",
})
c.subscribe(["image-uploaded"])
print("waiting for events (Ctrl+C to stop)...")
try:
    while True:
        msg = c.poll(1.0)
        if msg is None:
            continue
        if msg.error():
            print("error:", msg.error())
            continue
        print("got:", json.loads(msg.value()))
finally:
    c.close()