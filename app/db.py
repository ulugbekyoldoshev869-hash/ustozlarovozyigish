"""Ma'lumotlar bazasi.

DATABASE_URL berilsa PostgreSQL ishlatiladi (Railway Postgres), aks holda SQLite fayli.
Ikkalasida ham ovozlar bot yangilansa yoki qayta ishga tushsa saqlanib qoladi.
"""
import logging
import os
import sqlite3
from typing import Any, Optional

from . import config

log = logging.getLogger(__name__)

PG = bool(config.DATABASE_URL)
if PG:
    import psycopg
    from psycopg.rows import dict_row

    IntegrityError = psycopg.IntegrityError
else:
    IntegrityError = sqlite3.IntegrityError

_ID = "BIGSERIAL PRIMARY KEY" if PG else "INTEGER PRIMARY KEY AUTOINCREMENT"

SCHEMA = [
    f"""CREATE TABLE IF NOT EXISTS subjects (
        id   {_ID},
        name TEXT NOT NULL UNIQUE
    )""",
    f"""CREATE TABLE IF NOT EXISTS students (
        id         {_ID},
        full_name  TEXT NOT NULL,
        branch     TEXT NOT NULL DEFAULT '',
        school     TEXT NOT NULL DEFAULT '',
        subject_id BIGINT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
        grp        TEXT NOT NULL,
        photo      TEXT,
        UNIQUE (full_name, subject_id, grp)
    )""",
    f"""CREATE TABLE IF NOT EXISTS votes (
        id         {_ID},
        user_id    BIGINT NOT NULL,
        student_id BIGINT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        subject_id BIGINT NOT NULL,
        grp        TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE (user_id, subject_id, grp)
    )""",
    "CREATE INDEX IF NOT EXISTS idx_votes_student ON votes(student_id)",
    """CREATE TABLE IF NOT EXISTS users (
        user_id   BIGINT PRIMARY KEY,
        full_name TEXT,
        username  TEXT,
        joined_at TEXT
    )""",
    # /restart dan oldingi ovozlar shu yerga ko'chiriladi
    f"""CREATE TABLE IF NOT EXISTS votes_backup (
        id         {_ID},
        backup_at  TEXT NOT NULL,
        user_id    BIGINT NOT NULL,
        student_id BIGINT NOT NULL,
        subject_id BIGINT NOT NULL,
        grp        TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
]

_conn: Any = None


def _connect():
    if PG:
        return psycopg.connect(config.DATABASE_URL, autocommit=True, row_factory=dict_row)
    d = os.path.dirname(config.DB_PATH)
    if d:
        os.makedirs(d, exist_ok=True)
    c = sqlite3.connect(config.DB_PATH, check_same_thread=False, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def _sql(q: str) -> str:
    return q.replace("?", "%s") if PG else q


def q(sql: str, params: tuple = ()):
    """So'rovni bajaradi. PostgreSQL ulanishi uzilsa, bir marta qayta ulanadi."""
    global _conn
    for attempt in (1, 2):
        if _conn is None:
            _conn = _connect()
        try:
            return _conn.execute(_sql(sql), params)
        except IntegrityError:
            raise
        except Exception as e:
            if not PG or attempt == 2 or not (isinstance(e, psycopg.OperationalError) or _conn.closed):
                raise
            log.warning("Baza bilan aloqa uzildi, qayta ulanmoqda: %s", e)
            try:
                _conn.close()
            except Exception:
                pass
            _conn = None


def one(sql: str, params: tuple = ()):
    return q(sql, params).fetchone()


def many(sql: str, params: tuple = ()):
    return q(sql, params).fetchall()


def init() -> None:
    os.makedirs(config.PHOTOS_DIR, exist_ok=True)
    for stmt in SCHEMA:
        q(stmt)
    log.info("Baza: %s", "PostgreSQL" if PG else f"SQLite ({config.DB_PATH})")
    if "all" not in config.GROUPS and getattr(config, "TEACHER", None):
        # eski versiyada ustozlar 'all' guruhida edi
        q("UPDATE students SET grp=? WHERE grp='all'", (config.TEACHER,))
        q("UPDATE votes SET grp=? WHERE grp='all'", (config.TEACHER,))
    if PG:
        migrate_from_sqlite()
    remove_categories(getattr(config, "REMOVED_CATEGORIES", ()))


def remove_categories(groups) -> None:
    """Olib tashlangan bo'limlarni o'chiradi; boshqa bo'limlarning ovozlariga tegmaydi."""
    for g in groups:
        if g in config.GROUPS:
            continue
        n = one("SELECT COUNT(*) AS n FROM students WHERE grp=?", (g,))["n"]
        if not n:
            continue
        stamp = "removed-" + g + "-" + config.now().isoformat(timespec="seconds")
        q("""INSERT INTO votes_backup(backup_at, user_id, student_id, subject_id, grp, created_at)
             SELECT ?, user_id, student_id, subject_id, grp, created_at FROM votes
             WHERE grp=? OR student_id IN (SELECT id FROM students WHERE grp=?)""", (stamp, g, g))
        q("DELETE FROM votes WHERE grp=? OR student_id IN (SELECT id FROM students WHERE grp=?)", (g, g))
        q("DELETE FROM students WHERE grp=?", (g,))
        log.info("Bo'lim olib tashlandi: %s (%d nomzod), ovozlari votes_backup ga saqlandi", g, n)


def migrate_from_sqlite() -> None:
    """PostgreSQL bo'sh bo'lsa va eski SQLite fayli bo'lsa, undagi hamma ma'lumotni (ovozlar bilan) ko'chiradi."""
    path = config.DB_PATH
    if not os.path.isfile(path) or one("SELECT COUNT(*) AS n FROM students")["n"] > 0:
        return
    src = sqlite3.connect(path)
    src.row_factory = sqlite3.Row
    tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    total = {}
    with _conn.transaction():
        for t in ("subjects", "students", "users", "votes", "votes_backup"):
            if t not in tables:
                continue
            rows = src.execute(f"SELECT * FROM {t}").fetchall()
            if not rows:
                continue
            cols = rows[0].keys()
            sql = f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) ON CONFLICT DO NOTHING"
            with _conn.cursor() as cur:
                cur.executemany(sql, [tuple(r) for r in rows])
            if "id" in cols:
                _conn.execute(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), (SELECT COALESCE(MAX(id), 1) FROM {t}))")
            total[t] = len(rows)
    src.close()
    log.warning("SQLite'dan PostgreSQL'ga ko'chirildi: %s", total)


# ---------- users ----------
def upsert_user(user_id: int, full_name: str, username: Optional[str]) -> None:
    q(
        """INSERT INTO users(user_id, full_name, username, joined_at) VALUES (?,?,?,?)
           ON CONFLICT(user_id) DO UPDATE SET full_name=excluded.full_name, username=excluded.username""",
        (user_id, full_name, username, config.now().isoformat(timespec="seconds")),
    )


# ---------- subjects / students ----------
def get_or_create_subject(name: str) -> int:
    name = name.strip()
    row = one("SELECT id FROM subjects WHERE LOWER(name) = LOWER(?)", (name,))
    if row:
        return row["id"]
    return one("INSERT INTO subjects(name) VALUES (?) RETURNING id", (name,))["id"]


def subjects(grp: Optional[str] = None):
    """Kamida bitta nomzodi bor fanlar (grp berilsa, faqat shu bo'limdagilar)."""
    if grp is None:
        return many(
            """SELECT DISTINCT sub.id, sub.name FROM subjects sub
               JOIN students s ON s.subject_id = sub.id ORDER BY sub.name"""
        )
    return many(
        """SELECT DISTINCT sub.id, sub.name FROM subjects sub
           JOIN students s ON s.subject_id = sub.id WHERE s.grp=? ORDER BY sub.name""", (grp,)
    )


def groups_present() -> list[str]:
    have = {r["grp"] for r in many("SELECT DISTINCT grp FROM students")}
    return [g for g in config.GROUPS if g in have]


def subject(subject_id: int):
    return one("SELECT * FROM subjects WHERE id=?", (subject_id,))


def upsert_student(full_name, branch, school, subject_name, grp, photo=None) -> bool:
    """Nomzodni qo'shadi yoki yangilaydi. Yangi qo'shilsa True qaytaradi."""
    sid = get_or_create_subject(subject_name)
    row = one("SELECT id FROM students WHERE full_name=? AND subject_id=? AND grp=?", (full_name, sid, grp))
    if row:
        q("UPDATE students SET branch=?, school=?, photo=COALESCE(?, photo) WHERE id=?",
          (branch, school, photo, row["id"]))
        return False
    q("INSERT INTO students(full_name, branch, school, subject_id, grp, photo) VALUES (?,?,?,?,?,?)",
      (full_name, branch, school, sid, grp, photo))
    return True


def student(student_id: int):
    return one(
        """SELECT s.*, sub.name AS subject_name FROM students s
           JOIN subjects sub ON sub.id = s.subject_id WHERE s.id=?""",
        (student_id,),
    )


def set_photo(student_id: int, photo: str) -> bool:
    return q("UPDATE students SET photo=? WHERE id=?", (photo, student_id)).rowcount > 0


def delete_student(student_id: int) -> bool:
    return q("DELETE FROM students WHERE id=?", (student_id,)).rowcount > 0


def all_students_brief():
    return many(
        """SELECT s.id, s.full_name, s.branch, s.grp, sub.name AS subject_name,
                  (s.photo IS NOT NULL AND s.photo != '') AS has_photo
           FROM students s JOIN subjects sub ON sub.id = s.subject_id
           ORDER BY sub.name, s.grp, s.full_name"""
    )


# ---------- results ----------
_RESULT_SQL = """
SELECT s.id, s.full_name, s.branch, s.school, s.grp, s.subject_id,
       sub.name AS subject_name, COUNT(v.id) AS votes
FROM students s
JOIN subjects sub ON sub.id = s.subject_id
LEFT JOIN votes v ON v.student_id = s.id
{where}
GROUP BY s.id, s.full_name, s.branch, s.school, s.grp, s.subject_id, sub.name
ORDER BY {order}
"""


def results(subject_id: int, grp: str):
    """Fan (+ guruh) bo'yicha nomzodlar ovozlar soni bilan (ko'pidan kamiga)."""
    return many(
        _RESULT_SQL.format(where="WHERE s.subject_id=? AND s.grp=?", order="votes DESC, s.full_name"),
        (subject_id, grp),
    )


def groups_with_students(subject_id: int) -> list[str]:
    have = {r["grp"] for r in many("SELECT DISTINCT grp FROM students WHERE subject_id=?", (subject_id,))}
    return [g for g in config.GROUPS if g in have]


def students_alpha(subject_id: int, grp: str):
    return many("SELECT * FROM students WHERE subject_id=? AND grp=? ORDER BY full_name", (subject_id, grp))


def all_results():
    return many(_RESULT_SQL.format(where="", order="sub.name, s.grp, votes DESC, s.full_name"))


def top(limit: int = 10):
    """Barcha fanlar bo'yicha eng ko'p ovoz olganlar (kamida 1 ovoz)."""
    rows = many(_RESULT_SQL.format(where="", order="votes DESC, s.full_name"))
    return [r for r in rows if r["votes"] > 0][:limit]


# ---------- votes ----------
def user_vote(user_id: int, subject_id: int, grp: str):
    return one("SELECT * FROM votes WHERE user_id=? AND subject_id=? AND grp=?", (user_id, subject_id, grp))


def add_vote(user_id: int, st) -> bool:
    """Ovoz qo'shadi. Foydalanuvchi bu bo'limda allaqachon ovoz bergan bo'lsa False."""
    try:
        q("INSERT INTO votes(user_id, student_id, subject_id, grp, created_at) VALUES (?,?,?,?,?)",
          (user_id, st["id"], st["subject_id"], st["grp"], config.now().isoformat(timespec="seconds")))
        return True
    except IntegrityError:
        return False


def stats() -> dict:
    n = lambda sql: one(sql)["n"]
    return {
        "users": n("SELECT COUNT(*) AS n FROM users"),
        "voters": n("SELECT COUNT(DISTINCT user_id) AS n FROM votes"),
        "votes": n("SELECT COUNT(*) AS n FROM votes"),
        "students": n("SELECT COUNT(*) AS n FROM students"),
        "subjects": n("SELECT COUNT(DISTINCT subject_id) AS n FROM students"),
    }


def backup() -> str:
    """Ovozlarning nusxasini oladi. Qayerga saqlanganini qaytaradi."""
    stamp = config.now().isoformat(timespec="seconds")
    q("""INSERT INTO votes_backup(backup_at, user_id, student_id, subject_id, grp, created_at)
         SELECT ?, user_id, student_id, subject_id, grp, created_at FROM votes""", (stamp,))
    where = f"votes_backup jadvali ({stamp})"
    if not PG:
        os.makedirs(config.BACKUP_DIR, exist_ok=True)
        path = os.path.join(config.BACKUP_DIR, f"bot_{config.now():%Y%m%d_%H%M%S}.db")
        dst = sqlite3.connect(path)
        _conn.backup(dst)
        dst.close()
        where += f" va {path}"
    return where


def reset_votes() -> int:
    """Barcha ovozlarni o'chiradi (nomzodlar ro'yxati saqlanadi)."""
    return q("DELETE FROM votes").rowcount
