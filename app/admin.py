import logging
import os
from html import escape
from io import BytesIO

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from . import config, db, excel
from .keyboards import restart_confirm_kb
from .texts import split_long

router = Router()
router.message.filter(F.from_user.id.in_(config.ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(config.ADMIN_IDS))
log = logging.getLogger(__name__)

HELP = """🛠 <b>Admin buyruqlari</b>

/result — har bir bo'lim va fan bo'yicha 1-2-3 o'rinlar (Excel)
/resultall — barcha o'qituvchilar natijalari (Excel)
/restart — barcha ovozlarni o'chirib, 0 dan boshlash
/stats — qisqa statistika

<b>O'qituvchilarni boshqarish</b>
/template — Excel namunasini olish
📎 To'ldirilgan Excel (.xlsx) faylni botga yuboring — o'qituvchilar qo'shiladi/yangilanadi
/add Ism Familiya | Filial | Bo'lim [| Fan] — bitta nomzod qo'shish
/students — o'qituvchilar ro'yxati (ID lari bilan)
/photo ID — rasmga izoh (caption) qilib yozing, o'sha o'qituvchiga rasm qo'yiladi
/del ID — o'qituvchini o'chirish

⏳ Ovoz berish tugash vaqti: <b>{deadline}</b> ({left})"""


def stamp() -> str:
    return f"{config.now():%Y%m%d_%H%M}"


@router.message(Command("admin"))
async def admin_help(message: Message):
    await message.answer(HELP.format(deadline=config.deadline_text(), left=config.remaining_text() or 'yakunlangan'))


@router.message(Command("result"))
async def result(message: Message):
    data = excel.top3_xlsx()
    await message.answer_document(BufferedInputFile(data, f"top3_natijalar_{stamp()}.xlsx"),
                                  caption="🏆 Har bir bo'lim va fan bo'yicha 1-2-3 o'rinlar")


@router.message(Command("resultall"))
async def result_all(message: Message):
    data = excel.all_xlsx()
    await message.answer_document(BufferedInputFile(data, f"barcha_natijalar_{stamp()}.xlsx"),
                                  caption="📊 Barcha nomzodlar natijalari")


@router.message(Command("stats"))
async def stats(message: Message):
    s = db.stats()
    await message.answer(
        f"📈 <b>Statistika</b>\n\n"
        f"👥 Bot foydalanuvchilari: {s['users']}\n"
        f"🗳 Ovoz berganlar: {s['voters']}\n"
        f"✅ Jami ovozlar: {s['votes']}\n"
        f"🎓 Nomzodlar: {s['students']}\n"
        f"\n"
        f"⏳ Tugash vaqti: {config.deadline_text()} ({'ochiq' if config.voting_open() else 'yopilgan'})"
    )


@router.message(Command("restart"))
async def restart(message: Message):
    await message.answer(
        "⚠️ <b>Diqqat!</b> Barcha ovozlar o'chiriladi va hisob 0 dan boshlanadi.\n"
        "O'qituvchilar ro'yxati saqlanib qoladi. Davom etasizmi?",
        reply_markup=restart_confirm_kb(),
    )


@router.callback_query(F.data == "restart_yes")
async def restart_yes(call: CallbackQuery):
    backup = db.backup()
    n = db.reset_votes()
    log.warning("Admin %s barcha ovozlarni o'chirdi (%s ta). Nusxa: %s", call.from_user.id, n, backup)
    await call.answer("Bajarildi")
    await call.message.edit_text(
        f"✅ {n} ta ovoz o'chirildi. Hisob 0 dan boshlandi.\n"
        f"💾 Eski ma'lumotlar nusxasi: <code>{escape(backup)}</code>"
    )


@router.callback_query(F.data == "restart_no")
async def restart_no(call: CallbackQuery):
    await call.answer("Bekor qilindi")
    await call.message.edit_text("❌ Bekor qilindi. Ovozlar saqlanib qoldi.")


@router.message(Command("template"))
async def template(message: Message):
    await message.answer_document(
        BufferedInputFile(excel.template_xlsx(), "oqituvchilar_namuna.xlsx"),
        caption=("Namunani to'ldirib, shu botga yuboring.\n\n"
                 "• Rasm: bo'sh qoldirish, internet havolasi yoki serverdagi "
                 f"<code>{escape(config.PHOTOS_DIR)}</code> papkadagi fayl nomi.\n"
                 "Rasmni keyinroq /photo ID orqali ham qo'yish mumkin."),
    )


@router.message(F.document.file_name.lower().endswith(".xlsx"))
async def import_xlsx(message: Message, bot: Bot):
    buf = BytesIO()
    await bot.download(message.document, destination=buf)
    try:
        added, updated, errors = excel.import_students(buf.getvalue())
    except Exception as e:
        log.exception("Import xatosi")
        await message.answer(f"❌ Faylni o'qib bo'lmadi: {escape(str(e))}")
        return
    text = f"✅ Yuklandi.\n➕ Yangi: {added}\n♻️ Yangilandi: {updated}"
    if errors:
        text += f"\n\n⚠️ Xatolar ({len(errors)}):\n" + "\n".join(errors[:30])
    await message.answer(text)


@router.message(Command("add"))
async def add_student(message: Message, command: CommandObject):
    parts = [p.strip() for p in (command.args or "").split("|")]
    if len(parts) not in (3, 4):
        await message.answer("Format:\n<code>/add Ism Familiya | Filial | Bo'lim</code>\n"
                             "<code>/add Ism Familiya | Filial | Ustozlar | Fan</code>\n\n"
                             "Bo'limlar: " + ", ".join(config.CATEGORIES.values()))
        return
    name, branch, raw = parts[:3]
    grp = excel.normalize_category(raw)
    if not name or grp is None:
        await message.answer("❌ Ism yoki bo'lim noto'g'ri.")
        return
    subject = parts[3] if grp == config.TEACHER and len(parts) == 4 else config.CATEGORIES[grp]
    if grp == config.TEACHER and len(parts) != 4:
        await message.answer("❌ Ustoz uchun fanni ham yozing: <code>/add Ism | Filial | Ustozlar | Fan</code>")
        return
    new = db.upsert_student(name, branch, "", subject, grp)
    await message.answer("✅ Qo'shildi." if new else "♻️ Yangilandi.")


@router.message(Command("students"))
async def list_students(message: Message):
    rows = db.all_students_brief()
    if not rows:
        await message.answer("O'qituvchilar yo'q. /template orqali namunani oling.")
        return
    lines, last = [], None
    for r in rows:
        key = (r["subject_name"], r["grp"])
        if key != last:
            lines.append(f"\n<b>{escape(r['subject_name'])}</b>")
            last = key
        lines.append(f"<code>{r['id']}</code>. {escape(r['full_name'])} ({escape(r['branch'])})"
                     + ("" if r["has_photo"] else " 🚫📷"))
    for p in split_long("\n".join(lines)):
        await message.answer(p)


@router.message(Command("photo"), F.photo)
async def set_photo(message: Message, command: CommandObject):
    if not command.args or not command.args.strip().isdigit():
        await message.answer("Rasm izohiga <code>/photo ID</code> deb yozing (ID ni /students dan oling).")
        return
    sid = int(command.args.strip())
    if db.set_photo(sid, message.photo[-1].file_id):
        st = db.student(sid)
        await message.answer(f"✅ {escape(st['full_name'])} uchun rasm saqlandi.")
    else:
        await message.answer("❌ Bunday ID li o'qituvchi topilmadi.")


@router.message(Command("del"))
async def delete_student(message: Message, command: CommandObject):
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.answer("Format: <code>/del ID</code>")
        return
    st = db.student(int(arg))
    if st and db.delete_student(st["id"]):
        await message.answer(f"🗑 {escape(st['full_name'])} va unga berilgan ovozlar o'chirildi.")
    else:
        await message.answer("❌ Topilmadi.")
