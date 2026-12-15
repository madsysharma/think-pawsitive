# Optional API server (the website itself is static and needs no server).
# Runs on any container host: Cloud Run, Fly.io, Render, a VPS, or a Hugging Face Docker Space.
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY pawsitive ./pawsitive
COPY models ./models
COPY web ./web
COPY data/breed_labels.csv data/color_labels.csv ./data/
ENV PORT=7860 PAWSITIVE_DB=/tmp/pawsitive.sqlite
EXPOSE 7860
CMD ["sh", "-c", "uvicorn pawsitive.api:app --host 0.0.0.0 --port ${PORT}"]
