FROM python:3.11-alpine

RUN pip install --no-cache-dir pytz==2026.6 paho-mqtt==2.2.0

COPY app /app
COPY run.py /run.py

WORKDIR /app
CMD ["python3", "-u", "/run.py"]
