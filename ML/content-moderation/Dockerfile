FROM python:3.12-slim

WORKDIR /srv/moderation

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV MODERATION_MODELS_DIR=/srv/moderation/models
ENV MODERATION_DATA_DIR=/srv/moderation/data

EXPOSE 8012
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8012"]
