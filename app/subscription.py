import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.enums import ChatMemberStatus
from aiogram.types import CallbackQuery, Message, TelegramObject

from . import config, db
from .keyboards import subscribe_kb

log = logging.getLogger(__name__)

OK_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}

SUBSCRIBE_TEXT = (
    "👋 Assalomu alaykum!\n\n"
    "Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling, "
    "so'ng <b>«✅ Tekshirish»</b> tugmasini bosing."
)


async def unsubscribed_channels(bot: Bot, user_id: int) -> list[tuple[str, str]]:
    missing = []
    for chat_id, url in config.CHANNELS:
        try:
            m = await bot.get_chat_member(chat_id, user_id)
            ok = m.status in OK_STATUSES or (m.status == ChatMemberStatus.RESTRICTED and getattr(m, "is_member", False))
        except Exception as e:  # bot kanalda admin bo'lmasa shu yerga tushadi
            log.error("Obunani tekshirib bo'lmadi (%s): %s. Botni kanalga admin qiling!", chat_id, e)
            ok = False
        if not ok:
            missing.append((chat_id, url))
    return missing


class SubscriptionMiddleware(BaseMiddleware):
    """Kanalga obuna bo'lmagan foydalanuvchiga botdan foydalanishga ruxsat bermaydi."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)
        if isinstance(event, Message) and event.chat.type != "private":
            return None  # guruhlarda ishlamaydi
        db.upsert_user(user.id, user.full_name, user.username)

        if user.id in config.ADMIN_IDS:
            return await handler(event, data)
        if isinstance(event, CallbackQuery) and event.data == "check_sub":
            return await handler(event, data)

        missing = await unsubscribed_channels(data["bot"], user.id)
        if not missing:
            return await handler(event, data)

        kb = subscribe_kb(missing)
        if isinstance(event, CallbackQuery):
            await event.answer("Avval kanalga obuna bo'ling!", show_alert=True)
            await event.message.answer(SUBSCRIBE_TEXT, reply_markup=kb)
        else:
            await event.answer(SUBSCRIBE_TEXT, reply_markup=kb)
        return None
