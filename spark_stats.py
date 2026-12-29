from pyspark.sql import SparkSession

spark = (
    SparkSession.builder.master("local[3]")
    .appName("lfw-stats")
    .config("spark.driver.memory", "2g")
    .config("spark.sql.shuffle.partitions", "12")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("ERROR")

faces = spark.read.parquet("/out/faces_parquet").where("embedding IS NOT NULL")
faces.createOrReplaceTempView("faces")

print("\n== Top 10 people by number of images ==")
spark.sql("""
    SELECT person, count(*) AS images FROM faces
    GROUP BY person ORDER BY images DESC LIMIT 10
""").show(truncate=False)

print("== How many people have how many images ==")
spark.sql("""
    WITH per_person AS (SELECT person, count(*) AS n FROM faces GROUP BY person)
    SELECT CASE WHEN n = 1 THEN '1' WHEN n <= 4 THEN '2-4' WHEN n <= 9 THEN '5-9'
                WHEN n <= 49 THEN '10-49' ELSE '50+' END AS images_per_person,
           count(*) AS people
    FROM per_person GROUP BY 1 ORDER BY min(n)
""").show()

print("== Near-duplicates: same person, cosine similarity above 0.98 ==")
pairs = spark.sql("""
    SELECT a.image_path AS image_a, b.image_path AS image_b,
           aggregate(
               zip_with(a.embedding, b.embedding,
                        (x, y) -> CAST(x AS DOUBLE) * CAST(y AS DOUBLE)),
               CAST(0 AS DOUBLE), (acc, v) -> acc + v) AS cosine_sim
    FROM faces a JOIN faces b
      ON a.person = b.person AND a.image_path < b.image_path
""").cache()
pairs.createOrReplaceTempView("pairs")

spark.sql("SELECT count(*) AS pairs_compared FROM pairs").show()
spark.sql("SELECT count(*) AS near_duplicates FROM pairs WHERE cosine_sim > 0.98").show()
spark.sql("""
    SELECT image_a, image_b, round(cosine_sim, 4) AS sim FROM pairs
    WHERE cosine_sim > 0.98 ORDER BY sim DESC LIMIT 10
""").show(truncate=False)
spark.stop()