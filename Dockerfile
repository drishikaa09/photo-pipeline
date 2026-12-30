FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir torch==2.2.2 torchvision==0.17.2 --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir facenet-pytorch==2.6.0 confluent-kafka "psycopg[binary]" pgvector
RUN python -c "from facenet_pytorch import InceptionResnetV1; InceptionResnetV1(pretrained='vggface2')"
COPY worker.py pipeline_core.py pipeline_utils.py .
COPY sample/ sample/
CMD ["python", "-u", "worker.py"]