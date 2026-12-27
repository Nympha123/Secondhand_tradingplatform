FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY . /app
RUN mkdir -p /app/data
EXPOSE 8765
CMD ["python", "-m", "server.main", "--no-tcp", "--http-port", "8765"]
