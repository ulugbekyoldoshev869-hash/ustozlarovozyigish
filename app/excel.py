"""Excel eksport va import."""
from io import BytesIO

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import config, db

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TOP_FILLS = {1: "FFD966", 2: "D9D9D9", 3: "F4B183"}


def _sheet(ws, headers, rows, widths):
    ws.append(headers)
    for c in ws[1]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _save(wb) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def cat(grp: str) -> str:
    return config.CATEGORIES.get(grp, grp)


def fan(r) -> str:
    return r["subject_name"] if r["grp"] == config.TEACHER else "—"


def _grouped():
    """{(bo'lim, fan): [qatorlar ovozlar bo'yicha]}, bo'limlar menyudagi tartibda"""
    order = {g: i for i, g in enumerate(config.GROUPS)}
    rows = sorted(db.all_results(), key=lambda r: (order.get(r["grp"], 99), r["subject_name"], -r["votes"], r["full_name"]))
    groups: dict[tuple[str, str], list] = {}
    for r in rows:
        groups.setdefault((r["grp"], r["subject_name"]), []).append(r)
    return groups


def top3_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Top 3"
    rows, places = [], []
    for (grp, subj), items in _grouped().items():
        for i, r in enumerate(items[:3], 1):
            rows.append([cat(grp), fan(r), i, r["full_name"], r["branch"], r["votes"]])
            places.append(i)
    _sheet(ws, ["Bo'lim", "Fan", "O'rin", "Ism familiya", "Filial", "Ovozlar"], rows,
           [20, 20, 8, 30, 22, 10])
    for idx, p in enumerate(places, 2):
        for c in ws[idx]:
            c.fill = PatternFill("solid", fgColor=TOP_FILLS[p])
    ws.append([])
    ws.append([f"Hisobot vaqti: {config.now():%d.%m.%Y %H:%M}"])
    return _save(wb)


def all_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Bo'lim va fan bo'yicha"
    rows, n = [], 0
    overall = []
    for (grp, subj), items in _grouped().items():
        total = sum(r["votes"] for r in items) or 1
        for i, r in enumerate(items, 1):
            n += 1
            pct = round(r["votes"] * 100 / total, 1)
            rows.append([n, r["full_name"], r["branch"], cat(grp), fan(r), r["votes"], i, pct])
            overall.append(r)
    _sheet(ws, ["№", "Ism familiya", "Filial", "Bo'lim", "Fan", "Ovozlar",
                "O'rni", "Ulushi (%)"], rows,
           [6, 30, 22, 20, 20, 10, 8, 11])

    ws2 = wb.create_sheet("Umumiy reyting")
    overall.sort(key=lambda r: (-r["votes"], r["full_name"]))
    _sheet(ws2, ["O'rin", "Ism familiya", "Filial", "Bo'lim", "Fan", "Ovozlar"],
           [[i, r["full_name"], r["branch"], cat(r["grp"]), fan(r), r["votes"]]
            for i, r in enumerate(overall, 1)],
           [8, 30, 22, 20, 20, 10])

    s = db.stats()
    ws3 = wb.create_sheet("Statistika")
    for k, v in [("Hisobot vaqti", f"{config.now():%d.%m.%Y %H:%M}"),
                 ("Bot foydalanuvchilari", s["users"]), ("Ovoz berganlar", s["voters"]),
                 ("Jami ovozlar", s["votes"]), ("Nomzodlar", s["students"])]:
        ws3.append([k, v])
    ws3.column_dimensions["A"].width = 25
    ws3.column_dimensions["B"].width = 20
    return _save(wb)


# ---------- import ----------
TEMPLATE_HEADERS = ["Ism familiya", "Filial", "Bo'lim", "Fan", "Rasm"]


def template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "O'qituvchilar"
    _sheet(ws, TEMPLATE_HEADERS, [
        ["Aliyev Vali", "Chilonzor filiali", "Ustozlar", "Matematika", ""],
        ["Karimova Madina", "Yunusobod filiali", "Operatorlar", "", "madina.jpg"],
    ], [30, 22, 20, 18, 35])
    return _save(wb)


def normalize_group(v) -> str | None:
    s = str(v or "").strip().lower().replace(" ", "").replace("sinf", "")
    if s in ("1-6", "1–6"):
        return "1-6"
    if s in ("7-11", "7–11"):
        return "7-11"
    try:
        n = int(float(s))
    except ValueError:
        return None
    if 1 <= n <= 6:
        return "1-6"
    if 7 <= n <= 11:
        return "7-11"
    return None


def normalize_category(v: str) -> str | None:
    s = v.strip().lower().replace("‘", "'").replace("`", "'").replace("’", "'")
    if s.startswith("filial"):
        return "filial"
    if s.startswith("operator"):
        return "operator"
    if s.startswith("soha"):
        return "soha"
    if s.startswith("mobilograf"):
        return "mobilograf"
    if s.startswith(("ustoz", "o'qituvchi", "oqituvchi")):
        return "ustoz"
    for k, title in config.CATEGORIES.items():
        if s == title.lower():
            return k
    return None


def _col_map(header_row) -> dict[str, int]:
    keys = {
        "name": ("ism", "f.i.", "fio", "familiya"),
        "branch": ("filial",),
        "school": ("maktab",),
        "subject": ("fan",),
        "grp": ("bo'lim", "bo‘lim", "bo`lim", "bolim", "lavozim"),
        "photo": ("rasm", "foto", "photo"),
    }
    m = {}
    for idx, cell in enumerate(header_row):
        h = str(cell or "").strip().lower()
        for k, aliases in keys.items():
            if k not in m and any(h.startswith(a) for a in aliases):
                m[k] = idx
                break
    return m


def import_students(data: bytes) -> tuple[int, int, list[str]]:
    """Excel fayldan o'qituvchilarni yuklaydi: (qo'shildi, yangilandi, xatolar)."""
    wb = load_workbook(BytesIO(data), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return 0, 0, ["Fayl bo'sh"]
    m = _col_map(rows[0])
    if "name" not in m or ("subject" not in m and "grp" not in m):
        return 0, 0, ["Sarlavhada «Ism familiya» va «Bo'lim» (yoki «Fan») ustunlari bo'lishi shart"]

    def get(row, key):
        i = m.get(key)
        v = row[i] if i is not None and i < len(row) else None
        return str(v).strip() if v is not None else ""

    added = updated = 0
    errors = []
    for n, row in enumerate(rows[1:], 2):
        name, subject = get(row, "name"), get(row, "subject")
        raw_grp = get(row, "grp")
        if not name and not subject and not raw_grp:
            continue
        grp = normalize_category(raw_grp) if raw_grp else config.TEACHER
        if grp is None:
            errors.append(f"{n}-qator: bo'lim noto'g'ri ({raw_grp})")
            continue
        if grp != config.TEACHER:
            subject = config.CATEGORIES[grp]
        if not name or not subject:
            errors.append(f"{n}-qator: ism yoki fan yozilmagan")
            continue
        photo = get(row, "photo") or None
        if db.upsert_student(name, get(row, "branch"), get(row, "school"), subject, grp, photo):
            added += 1
        else:
            updated += 1
    return added, updated, errors
