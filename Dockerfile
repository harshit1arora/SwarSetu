FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY setup_model.py .
RUN python setup_model.py
COPY *.py ./
COPY backend/ backend/
COPY frontend/ frontend/
COPY public/ public/
COPY data/ data/
COPY voices/ voices/
RUN useradd --system --uid 10001 swarsetu && mkdir /data && chown swarsetu /data
USER swarsetu
ENV BIND_HOST=0.0.0.0
EXPOSE 8080
CMD ["python","server.py","--port","8080","--db","/data/swarsetu.sqlite3"]
