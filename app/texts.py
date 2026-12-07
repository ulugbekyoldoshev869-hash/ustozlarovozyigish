from html import escape

from . import config

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def place(i: int) -> str:
    return MEDALS.get(i, f"{i}.")


def results_text(subject_name: str, grp: str, rows) -> str:
    total = sum(r["votes"] for r in rows)
    lines = [f"📊 <b>{escape(subject_name)}</b> natijalari:\n"]
    if not rows:
        lines.append("Bu fanda hozircha o'qituvchilar yo'q.")
    for i, r in enumerate(rows, 1):
        branch = f" ({escape(r['branch'])})" if r["branch"] else ""
        lines.append(f"{place(i)} {escape(r['full_name'])}{branch} — <b>{r['votes']}</b> ovoz")
    lines.append(f"\nJami ovozlar: <b>{total}</b>")
    lines.append(status_line())
    return "\n".join(lines)


def top_text(rows) -> str:
    lines = ["🏆 <b>Barcha bo'limlar bo'yicha TOP-10</b>\n"]
    if not rows:
        lines.append("Hozircha ma'lumot yo'q.")
    for i, r in enumerate(rows, 1):
        lines.append(
            f"{place(i)} <b>{escape(r['full_name'])}</b>\n"
            f"     {escape(r['subject_name'])}{', ' + escape(r['branch']) if r['branch'] else ''} — <b>{r['votes']}</b> ovoz"
        )
    lines.append("\n" + status_line())
    return "\n".join(lines)


def student_card(st) -> str:
    return (
        f"👤 <b>{escape(st['full_name'])}</b>\n\n"
        + (f"📚 Fan: {escape(st['subject_name'])}\n" if st['grp'] == config.TEACHER
           else f"💼 Bo'lim: {escape(st['subject_name'])}\n")
        + (f"🏫 Maktab: {escape(st['school'])}\n" if st['school'] else "")
        + (f"💼 Lavozim: {escape(st['branch'] or '—')}\n\n" if st['grp'] == "soha"
           else f"📍 Filial: {escape(st['branch'] or '—')}\n\n")
        + "Shu nomzodga ovoz berasizmi?"
    )


def status_line() -> str:
    if config.voting_open():
        return f"⏳ Ovoz berish tugashiga <b>{config.remaining_text()}</b> qoldi ({config.deadline_text()})."
    return "🔒 Ovoz berish yakunlangan."


def time_text() -> str:
    if config.voting_open():
        return (f"⏳ Ovoz berish tugashiga qoldi:\n\n<b>{config.remaining_text()}</b>\n\n"
                f"📅 Tugash vaqti: {config.deadline_text()} (Toshkent vaqti)")
    return f"🔒 Ovoz berish yakunlangan ({config.deadline_text()}).\nNatijalarni ko'rishingiz mumkin."


CLOSED_TEXT = (
    "🔒 Ovoz berish muddati tugagan ({deadline}).\n"
    "Natijalarni «📊 Umumiy natijalar» va «🏆 Top natijalar» bo'limlarida ko'rishingiz mumkin."
)


def split_long(text: str, limit: int = 4000) -> list[str]:
    parts, buf = [], ""
    for line in text.split("\n"):
        if len(buf) + len(line) + 1 > limit:
            parts.append(buf)
            buf = ""
        buf += line + "\n"
    if buf.strip():
        parts.append(buf)
    return parts
