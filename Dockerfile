FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY server.py settings.py railway_start.py index.html *.js style.css sample.json ./
COPY hosted/assets/archive.js ./hosted/assets/archive.js
COPY vault ./vault
COPY demo ./demo
CMD ["python","railway_start.py"]
