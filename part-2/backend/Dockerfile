FROM python:3.13-slim
WORKDIR /srv
COPY part-2/backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared/catalog.py part-2/backend/main.py ./
USER nobody
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
