FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Tashkent
WORKDIR /bot
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py oqituvchilar*.xlsx ./
COPY app ./app
COPY photos ./photos
# Baza shu papkada saqlanadi. Railway'da Volume'ni /bot/data ga ulang.
RUN mkdir -p /bot/data
CMD ["python", "bot.py"]
