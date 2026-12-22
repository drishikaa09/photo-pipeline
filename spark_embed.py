import sys
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, FloatType, StringType, StructField, StructType

ROOT = "/data/lfw_funneled"
OUT = "/out/faces_parquet"
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else None

SCHEMA = StructType(
    [
        StructField("image_path", StringType()),
        StructField("person", StringType()),
        StructField("embedding", ArrayType(FloatType())),
    ]
)


def embed_partition(rows):
    import torch
    from facenet_pytorch import MTCNN, InceptionResnetV1
    from PIL import Image

    torch.set_num_threads(1)
    mtcnn = MTCNN(image_size=160, margin=20)
    model = InceptionResnetV1(pretrained="vggface2").eval()
    for path, person in rows:
        emb = None
        try:
            face = mtcnn(Image.open(path).convert("RGB"))
            if face is not None:
                with torch.no_grad():
                    emb = [float(x) for x in model(face.unsqueeze(0))[0].numpy()]
        except Exception:  # noqa: BLE001 - one bad image must not fail the batch
            emb = None
        yield (path, person, emb)


spark = (
    SparkSession.builder.master("local[3]")
    .appName("lfw-embed")
    .config("spark.driver.memory", "1g")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("WARN")

paths = sorted(str(p) for p in Path(ROOT).rglob("*.jpg"))
if LIMIT:
    paths = paths[:: max(1, len(paths) // LIMIT)][:LIMIT]
rows = [(p, Path(p).parent.name) for p in paths]

rdd = spark.sparkContext.parallelize(rows, 12).mapPartitions(embed_partition)
result = spark.createDataFrame(rdd, SCHEMA).withColumn("initial", F.substring("person", 1, 1))
result.write.mode("overwrite").partitionBy("initial").parquet(OUT)

check = spark.read.parquet(OUT)
print("rows:", check.count(), "| with embedding:", check.filter(F.col("embedding").isNotNull()).count())
spark.stop()