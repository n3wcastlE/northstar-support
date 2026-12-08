FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY dashboard dashboard
COPY knowledge_base knowledge_base
COPY fixtures fixtures
ENV SUPPORT_DATA=/app/data
EXPOSE 8000
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
