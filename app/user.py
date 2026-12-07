import logging
import os

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, FSInputFile, Message

from . import config, db
from . import keyboards as kb
from .subscription import unsubscribed_channels
from .texts import CLOSED_TEXT, results_text, split_long, status_line, student_card, time_text, top_text

router = Router()
log = logging.getLogger(__name__)

WELCOME = (
    "Assalomu alaykum! 👋\n\n"
    "Bu bot orqali xodimlar va ustozlarga ovoz berishingiz va natijalarni kuzatishingiz mumkin.\n"
    "Quyidagi tugmalardan birini tanlang 👇"
)


async def safe_delete(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


async def safe_edit(message: Message, text: str, reply_markup=None) -> None:
    """Xabarni tahrirlaydi; bo'lmasa (masalan rasmli xabar) yangisini yuboradi."""
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except Exception:
        await safe_delete(message)
        await message.answer(text, reply_markup=reply_markup)


def welcome() -> str:
    return WELCOME + "\n\n" + status_line()


@router.message(CommandStart())
async def start(message: Message):
    await message.answer(welcome(), reply_markup=kb.main_menu())


@router.callback_query(F.data == "check_sub")
async def check_sub(call: CallbackQuery, bot: Bot):
    if await unsubscribed_channels(bot, call.from_user.id):
        await call.answer("❗️ Siz hali kanalga obuna bo'lmagansiz.", show_alert=True)
        return
    await call.answer("✅ Rahmat!")
    await safe_delete(call.message)
    await call.message.answer(welcome(), reply_markup=kb.main_menu())


@router.callback_query(F.data == "noop")
async def noop(call: CallbackQuery):
    await call.answer()


# ---------- asosiy menyu ----------
VOTE_TITLE = "🗳 Bo'limni tanlang:"
RES_TITLE = "📊 Natijalarni ko'rish uchun bo'limni tanlang:"


def what(grp: str) -> str:
    return "fan" if grp == config.TEACHER else "bo'lim"


@router.message(F.text == kb.BTN_VOTE)
async def vote_menu(message: Message):
    if not config.voting_open():
        await message.answer(CLOSED_TEXT.format(deadline=config.deadline_text()))
        return
    groups = db.groups_present()
    if not groups:
        await message.answer("Hozircha nomzodlar qo'shilmagan.")
        return
    await message.answer(VOTE_TITLE, reply_markup=kb.categories_kb("v", groups))


@router.message(F.text == kb.BTN_RESULTS)
async def results_menu(message: Message):
    groups = db.groups_present()
    if not groups:
        await message.answer("Hozircha nomzodlar qo'shilmagan.")
        return
    await message.answer(RES_TITLE, reply_markup=kb.categories_kb("r", groups))


@router.message(F.text == kb.BTN_TIME)
async def time_left(message: Message):
    await message.answer(time_text())


@router.message(F.text == kb.BTN_TOP)
async def top_menu(message: Message):
    await message.answer(top_text(db.top(10)))


async def show_subjects(message: Message, mode: str, grp: str):
    title = ("📚 Fan tanlang:" if mode == "v" else "📊 Natijalar uchun fan tanlang:")
    await safe_edit(message, f"<b>{config.CATEGORIES[grp]}</b>\n\n{title}", kb.subjects_kb(mode, db.subjects(grp), grp))


async def open_section(call: CallbackQuery, mode: str, subject_id: int, grp: str):
    """Fan (ustozlar) yoki bo'lim (boshqalar) ochilganda: ro'yxat yoki natijalar."""
    subj = db.subject(subject_id)
    if mode == "r":
        parts = split_long(results_text(subj["name"], grp, db.results(subject_id, grp)))
        for p in parts[:-1]:
            await call.message.answer(p)
        await safe_edit(call.message, parts[-1], kb.back_kb("r", grp))
        return
    await show_student_list(call.message, call.from_user.id, subject_id, grp)


@router.callback_query(kb.CatCB.filter())
async def choose_category(call: CallbackQuery, callback_data: kb.CatCB):
    mode, grp = callback_data.mode, callback_data.grp
    if mode == "v" and not config.voting_open():
        await call.answer("Ovoz berish muddati tugagan", show_alert=True)
        return
    subs = db.subjects(grp)
    if not subs:
        await call.answer("Bu bo'limda hozircha nomzodlar yo'q", show_alert=True)
        return
    await call.answer()
    if grp == config.TEACHER:
        await show_subjects(call.message, mode, grp)
    else:
        await open_section(call, mode, subs[0]["id"], grp)


@router.callback_query(kb.SubjCB.filter())
async def choose_subject(call: CallbackQuery, callback_data: kb.SubjCB):
    if callback_data.mode == "v" and not config.voting_open():
        await call.answer("Ovoz berish muddati tugagan", show_alert=True)
        return
    if not db.subject(callback_data.subject_id):
        await call.answer("Fan topilmadi", show_alert=True)
        return
    await call.answer()
    await open_section(call, callback_data.mode, callback_data.subject_id, callback_data.grp)


@router.callback_query(kb.BackCB.filter())
async def go_back(call: CallbackQuery, callback_data: kb.BackCB):
    await call.answer()
    if callback_data.to == "subj" and callback_data.grp:
        await show_subjects(call.message, callback_data.mode, callback_data.grp)
        return
    title = VOTE_TITLE if callback_data.mode == "v" else RES_TITLE
    await safe_edit(call.message, title, kb.categories_kb(callback_data.mode, db.groups_present()))


async def show_student_list(message: Message, user_id: int, subject_id: int, grp: str, page: int = 0):
    subj = db.subject(subject_id)
    if db.user_vote(user_id, subject_id, grp):
        text = f"ℹ️ Siz bu {what(grp)} bo'yicha allaqachon ovoz bergansiz.\n\n" + \
               results_text(subj["name"], grp, db.results(subject_id, grp))
        await safe_edit(message, text, kb.back_kb("v", grp))
        return
    students = db.students_alpha(subject_id, grp)
    if not students:
        await safe_edit(message, f"📚 {subj['name']}\n\nHozircha nomzodlar yo'q.", kb.back_kb("v", grp))
        return
    await safe_edit(
        message,
        f"📚 <b>{subj['name']}</b>\n\nOvoz bermoqchi bo'lgan nomzodni tanlang:",
        kb.students_kb(students, subject_id, grp, page),
    )


@router.callback_query(kb.PageCB.filter())
async def paginate(call: CallbackQuery, callback_data: kb.PageCB):
    await call.answer()
    await show_student_list(call.message, call.from_user.id, callback_data.subject_id,
                            callback_data.grp, callback_data.page)


# ---------- o'qituvchi kartasi ----------
def photo_input(photo: str):
    if photo.startswith(("http://", "https://")):
        return photo
    local = os.path.join(config.PHOTOS_DIR, photo)
    if os.path.isfile(local):
        return FSInputFile(local)
    return photo  # Telegram file_id


@router.callback_query(kb.StuCB.filter())
async def show_student(call: CallbackQuery, callback_data: kb.StuCB):
    if not config.voting_open():
        await call.answer("Ovoz berish muddati tugagan", show_alert=True)
        return
    st = db.student(callback_data.student_id)
    if not st:
        await call.answer("Nomzod topilmadi", show_alert=True)
        return
    await call.answer()
    await safe_delete(call.message)
    caption, markup = student_card(st), kb.confirm_kb(st["id"])
    if st["photo"]:
        try:
            await call.message.answer_photo(photo_input(st["photo"]), caption=caption, reply_markup=markup)
            return
        except Exception as e:
            log.warning("Rasm yuborilmadi (o'qituvchi %s): %s", st["id"], e)
    await call.message.answer(caption, reply_markup=markup)


@router.callback_query(kb.ConfirmCB.filter(F.action == "no"))
async def cancel_vote(call: CallbackQuery, callback_data: kb.ConfirmCB):
    await call.answer("Bekor qilindi")
    st = db.student(callback_data.student_id)
    await safe_delete(call.message)
    if st and config.voting_open():
        msg = await call.message.answer("⏳")
        await show_student_list(msg, call.from_user.id, st["subject_id"], st["grp"])


@router.callback_query(kb.ConfirmCB.filter(F.action == "yes"))
async def confirm_vote(call: CallbackQuery, callback_data: kb.ConfirmCB):
    if not config.voting_open():
        await call.answer("Ovoz berish muddati tugagan", show_alert=True)
        await safe_delete(call.message)
        return
    st = db.student(callback_data.student_id)
    if not st:
        await call.answer("Nomzod topilmadi", show_alert=True)
        return
    ok = db.add_vote(call.from_user.id, st)
    await safe_delete(call.message)
    head = ("✅ <b>Ovozingiz qabul qilindi!</b> Rahmat!\n\n" if ok
            else f"ℹ️ Siz bu {what(st['grp'])} bo'yicha allaqachon ovoz bergansiz.\n\n")
    await call.answer("Ovozingiz qabul qilindi!" if ok else "Siz allaqachon ovoz bergansiz")
    text = head + results_text(st["subject_name"], st["grp"], db.results(st["subject_id"], st["grp"]))
    for p in split_long(text):
        await call.message.answer(p)
