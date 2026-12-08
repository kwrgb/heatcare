# HeatCare demo for a public link (Google Cloud Run).
# Runs on the sample provider: no AI key is in the image and no AI call is made.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HEATCARE_PROVIDER=sample \
    HEATCARE_SESSIONS=visitor \
    HEATCARE_SKIP_DOTENV=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN rm -f .env .env.* .heatcare_usage.json
CMD exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080}
