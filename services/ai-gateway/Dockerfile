FROM python:3.12-slim
RUN useradd -r -u 10001 app && mkdir -p /var/log/ai-gateway && chown app /var/log/ai-gateway
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && python -m spacy download en_core_web_md
COPY main.py .
USER app
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
