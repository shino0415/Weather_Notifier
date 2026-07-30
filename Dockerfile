FROM python:3.12-slim

# 日本時間で動かすためのタイムゾーン設定
ENV TZ=Asia/Tokyo
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./
COPY config.yaml /app/config.yaml

# ログをバッファリングせず即座に出力する（docker logsで確認しやすくするため）
ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]
