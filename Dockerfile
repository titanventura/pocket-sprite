FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY agent ./agent
ENV PORT=8080 DB_PATH=/data/pocket.db
CMD ["python3", "-m", "app.server"]
