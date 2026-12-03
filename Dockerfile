FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY social ./social
COPY sql ./sql
COPY app.py .
RUN useradd --system --uid 10001 registry && mkdir /data && chown registry /data
USER registry
ENV SOCIAL_HOST=0.0.0.0 PORT=8080 SOCIAL_DB=/data/social.sqlite3
EXPOSE 8080
CMD ["python", "app.py"]
