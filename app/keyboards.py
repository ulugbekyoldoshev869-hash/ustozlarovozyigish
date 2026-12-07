from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from . import config

BTN_VOTE = "🗳 Ovoz berish"
BTN_RESULTS = "📊 Umumiy natijalar"
BTN_TOP = "🏆 Top natijalar"
BTN_TIME = "⏳ Qolgan vaqt"

PAGE_SIZE = 15


class CatCB(CallbackData, prefix="cat"):
    mode: str  # v = ovoz berish, r = natijalar
    grp: str


class SubjCB(CallbackData, prefix="subj"):
    mode: str  # v = ovoz berish, r = natijalar
    subject_id: int
    grp: str = config.TEACHER


class GrpCB(CallbackData, prefix="grp"):
    mode: str
    subject_id: int
    grp: str


class PageCB(CallbackData, prefix="pg"):
    subject_id: int
    grp: str
    page: int


class StuCB(CallbackData, prefix="stu"):
    student_id: int


class ConfirmCB(CallbackData, prefix="cf"):
    action: str  # yes / no
    student_id: int


class BackCB(CallbackData, prefix="back"):
    to: str  # cat (bo'limlar) / subj (fanlar)
    mode: str
    subject_id: int = 0
    grp: str = ""


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_VOTE), KeyboardButton(text=BTN_RESULTS)],
            [KeyboardButton(text=BTN_TOP), KeyboardButton(text=BTN_TIME)],
        ],
        resize_keyboard=True,
    )


def subscribe_kb(channels: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for i, (_, url) in enumerate(channels, 1):
        b.row(InlineKeyboardButton(text=f"📢 {i}-kanalga obuna bo'lish" if len(channels) > 1 else "📢 Kanalga obuna bo'lish", url=url))
    b.row(InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub"))
    return b.as_markup()


def categories_kb(mode: str, groups) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for g in groups:
        b.button(text=config.CATEGORIES[g], callback_data=CatCB(mode=mode, grp=g))
    b.adjust(1)
    return b.as_markup()


def subjects_kb(mode: str, subjects, grp: str = config.TEACHER) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for s in subjects:
        b.button(text=s["name"], callback_data=SubjCB(mode=mode, subject_id=s["id"], grp=grp))
    b.adjust(2)
    b.row(InlineKeyboardButton(text="⬅️ Orqaga", callback_data=BackCB(to="cat", mode=mode).pack()))
    return b.as_markup()


def back_kb(mode: str, grp: str) -> InlineKeyboardMarkup:
    """Ro'yxat/natijadan orqaga: ustozlarda fanlarga, boshqalarda bo'limlarga."""
    to = "subj" if grp == config.TEACHER else "cat"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⬅️ Orqaga", callback_data=BackCB(to=to, mode=mode, grp=grp).pack())
    ]])


def groups_kb(mode: str, subject_id: int, groups=config.GROUPS) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for g in groups:
        b.button(text=f"{g} sinf", callback_data=GrpCB(mode=mode, subject_id=subject_id, grp=g))
    b.button(text="⬅️ Orqaga", callback_data=BackCB(to="subj", mode=mode))
    b.adjust(len(groups) or 1, 1)
    return b.as_markup()


def students_kb(students, subject_id: int, grp: str, page: int = 0) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    chunk = students[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    for s in chunk:
        label = s["full_name"] + (f" — {s['branch']}" if s["branch"] else "")
        b.row(InlineKeyboardButton(text=label[:60], callback_data=StuCB(student_id=s["id"]).pack()))
    pages = (len(students) - 1) // PAGE_SIZE + 1
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton(text="◀️", callback_data=PageCB(subject_id=subject_id, grp=grp, page=page - 1).pack()))
        nav.append(InlineKeyboardButton(text=f"{page + 1}/{pages}", callback_data="noop"))
        if page < pages - 1:
            nav.append(InlineKeyboardButton(text="▶️", callback_data=PageCB(subject_id=subject_id, grp=grp, page=page + 1).pack()))
        b.row(*nav)
    b.row(*back_kb("v", grp).inline_keyboard[0])
    return b.as_markup()


def confirm_kb(student_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="❌ Bekor qilish", callback_data=ConfirmCB(action="no", student_id=student_id).pack()),
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=ConfirmCB(action="yes", student_id=student_id).pack()),
    ]])


def back_to_groups_kb(mode: str, subject_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⬅️ Orqaga", callback_data=BackCB(to="grp", mode=mode, subject_id=subject_id).pack())
    ]])


def restart_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Ha, 0 dan boshlash", callback_data="restart_yes"),
        InlineKeyboardButton(text="❌ Yo'q", callback_data="restart_no"),
    ]])
