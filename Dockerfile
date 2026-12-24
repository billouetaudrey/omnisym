FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

COPY app.py .
COPY app ./app

EXPOSE 6505

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "6505"]
