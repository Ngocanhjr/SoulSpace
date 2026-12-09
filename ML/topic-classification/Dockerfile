FROM python:3.12-slim
WORKDIR /srv/topics
ENV HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch>=2.6,<3' && \
    pip install --no-cache-dir -r requirements.txt
COPY config config
COPY app app
USER 65534:65534
EXPOSE 8011
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8011", "--workers", "1"]
