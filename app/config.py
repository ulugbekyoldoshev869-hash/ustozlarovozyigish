"""Sozlamalar .env faylidan o'qiladi."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# Admin Telegram ID lari, vergul bilan: 123456,789012
ADMIN_IDS = {
    int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x
}

# Majburiy obuna kanallari, vergul bilan.
# Ochiq kanal:  @kanal_nomi
# Yopiq kanal:  -1001234567890|https://t.me/+taklif_havolasi
CHANNELS: list[tuple[str, str]] = []
for raw in os.getenv("CHANNELS", "").split(","):
    raw = raw.strip()
    if not raw:
        continue
    if "|" in raw:
        chat_id, url = (p.strip() for p in raw.split("|", 1))
    else:
        chat_id, url = raw, f"https://t.me/{raw.lstrip('@')}"
    CHANNELS.append((chat_id, url))

TZ = ZoneInfo(os.getenv("TIMEZONE", "Asia/Tashkent"))

# Ovoz berish tugash vaqti (shu vaqtgacha ovoz berish mumkin)
DEADLINE = datetime.strptime(
    os.getenv("VOTING_DEADLINE", "2026-12-25 23:59"), "%Y-%m-%d %H:%M"
).replace(tzinfo=TZ)

# PostgreSQL (Railway Postgres). Berilsa SQLite o'rniga shu ishlatiladi.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# Railway'da volume ulansa, baza avtomatik o'sha joyda saqlanadi
DATA_DIR = os.getenv("DATA_DIR") or os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or "data"
DB_PATH = os.getenv("DB_PATH") or os.path.join(DATA_DIR, "bot.db")
BACKUP_DIR = os.getenv("BACKUP_DIR") or os.path.join(DATA_DIR, "backups")
# O'qituvchilar rasmlari loyiha ichida (rasmlar kod bilan birga yuklanadi)
PHOTOS_DIR = os.getenv("PHOTOS_DIR", "photos")

ON_RAILWAY = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID"))
HAS_VOLUME = bool(os.getenv("RAILWAY_VOLUME_MOUNT_PATH"))

# Baza bo'sh bo'lsa, birinchi ishga tushishda shu Excel fayldan o'qituvchilar yuklanadi
SEED_FILE = os.getenv("SEED_FILE", "oqituvchilar.xlsx")

# O'qituvchilarda sinf yo'q: hammasi bitta guruhda
# Bo'limlar (tartibi menyudagi tartib). "ustoz" bo'limida fan tanlanadi, qolganlarida to'g'ridan-to'g'ri ro'yxat chiqadi.
CATEGORIES = {
    "filial": "Filial menejerlari",
    "operator": "Operatorlar",
    "soha": "Soha menejerlari",
    "ustoz": "Ustozlar",
}
TEACHER = "ustoz"
# Olib tashlangan bo'limlar: ishga tushganda ularning nomzodlari va ovozlari o'chiriladi
# (ovozlar oldin votes_backup jadvaliga nusxalanadi). Boshqa bo'limlarga tegilmaydi.
REMOVED_CATEGORIES = ("mobilograf",)
GROUPS = tuple(CATEGORIES)
G = TEACHER


def now() -> datetime:
    return datetime.now(TZ)


def voting_open() -> bool:
    return now() <= DEADLINE


def remaining_text() -> str:
    """Tugashiga qancha vaqt qolgani: 17 kun 11 soat 19 daqiqa."""
    secs = int((DEADLINE - now()).total_seconds())
    if secs <= 0:
        return ""
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days} kun")
    if days or hours:
        parts.append(f"{hours} soat")
    parts.append(f"{minutes} daqiqa")
    return " ".join(parts)


def deadline_text() -> str:
    return DEADLINE.strftime("%d.%m.%Y %H:%M")
