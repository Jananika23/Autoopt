FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y build-essential

RUN pip install --no-cache-dir \
    numpy \
    numba \
    psutil \
    torch

COPY backend /app/backend

CMD ["python"]
