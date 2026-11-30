FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY requirements.txt requirements-local.txt ./
RUN pip install --no-cache-dir -r requirements-local.txt
COPY app ./app
ENV WHISPER_MODEL_DIR=/opt/whisper-base
RUN python -m app.speech && chmod -R a+rX /opt/whisper-base
ENV DATABASE_URL=sqlite:////data/workshop.db
RUN mkdir -p /data && useradd --system workshop && chown workshop /data
USER workshop
EXPOSE 8000
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]

