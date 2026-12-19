import asyncio
import logging
import os
from datetime import datetime
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN") or os.getenv("BOT_TOKEN", "")
PORT = int(os.getenv("PORT", 10000))
ADMIN_IDS = [7587884159, 6160816946]
MIN_STARS_WITHDRAW = 200

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Стан у пам'яті (для продакшну краще підключити SQLite/PostgreSQL)
tickets: dict[int, dict] = {}
ticket_counter = 1

withdrawals: dict[int, dict] = {}
withdraw_counter = 1

# Тимчасовий мапінг повідомлень для reply-to-chat адмінів
admin_msg_to_user: dict[int, int] = {}

router = Router()


class SupportStates(StatesGroup):
    waiting_ticket_text = State()


class WithdrawStates(StatesGroup):
    waiting_gift_details = State()
    waiting_stars_amount = State()
    waiting_stars_username = State()


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💸 Вывод средств", callback_data="withdraw_menu")],
            [InlineKeyboardButton(text="🆘 Написать в поддержку", callback_data="support_new")],
            [InlineKeyboardButton(text="📋 Мои заявки", callback_data="my_tickets")],
        ]
    )


def withdraw_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎁 Подарки (без мин. суммы)", callback_data="wd_gift")],
            [InlineKeyboardButton(text=f"⭐ Звёзды (от {MIN_STARS_WITHDRAW} Stars)", callback_data="wd_stars")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")],
        ]
    )


def back_to_main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")]
        ]
    )


def admin_withdraw_kb(wd_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Выплачено", callback_data=f"wd_ok:{wd_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"wd_no:{wd_id}"),
            ]
        ]
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Привет! Это бот <b>AnMi поддержка и вывод средств</b>.

"
        "Выберите нужный раздел:",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "back_main")
async def cb_back_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "👋 Выберите нужный раздел:",
        reply_markup=main_menu_kb(),
    )
    await callback.answer()


# ==================== ВИВІД КОШТІВ ====================

@router.callback_query(F.data == "withdraw_menu")
async def cb_withdraw_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "💸 <b>Вывод средств</b>

"
        "• <b>Подарки</b> — без минимальной суммы
"
        f"• <b>Telegram Stars</b> — минимум <b>{MIN_STARS_WITHDRAW} Stars</b>

"
        "Выберите способ вывода:",
        parse_mode="HTML",
        reply_markup=withdraw_menu_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "wd_gift")
async def cb_wd_gift(callback: CallbackQuery, state: FSMContext):
    await state.set_state(WithdrawStates.waiting_gift_details)
    await callback.message.edit_text(
        "🎁 <b>Вывод подарков</b> (без минимальной суммы)

"
        "Напишите одним сообщением название подарка и ваш @username для отправки:",
        parse_mode="HTML",
        reply_markup=back_to_main_kb(),
    )
    await callback.answer()


@router.message(WithdrawStates.waiting_gift_details)
async def process_gift_details(message: Message, state: FSMContext, bot: Bot):
    global withdraw_counter
    text = (message.text or "").strip()
    if not text:
        await message.answer("Пожалуйста, напишите текстом название подарка и @username.")
        return

    wd_id = withdraw_counter
    withdraw_counter += 1
    withdrawals[wd_id] = {
        "id": wd_id,
        "user_id": message.from_user.id,
        "username": message.from_user.username or "без юзернейма",
        "type": "Подарок",
        "amount": "без мин. лимита",
        "details": text,
        "status": "⏳ В обработке",
        "time": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }
    await state.clear()

    await message.answer(
        f"✅ Заявка на вывод подарка <b>#{wd_id}</b> создана!
"
        "Ожидайте подтверждения администратора.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )

    admin_text = (
        f"🆕 <b>Заявка на вывод #{wd_id}</b>
"
        f"👤 Игрок: <code>{message.from_user.id}</code> (@{withdrawals[wd_id]['username']})
"
        f"🎁 Способ: <b>Подарок</b>
"
        f"📝 Детали: {text}"
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                admin_text,
                parse_mode="HTML",
                reply_markup=admin_withdraw_kb(wd_id),
            )
        except Exception as e:
            logger.error(f"Не удалось отправить заявку админу {admin_id}: {e}")


@router.callback_query(F.data == "wd_stars")
async def cb_wd_stars(callback: CallbackQuery, state: FSMContext):
    await state.set_state(WithdrawStates.waiting_stars_amount)
    await callback.message.edit_text(
        f"⭐ <b>Вывод Telegram Stars</b>

"
        f"Минимальная сумма: <b>{MIN_STARS_WITHDRAW} Stars</b>.
"
        "Введите количество звёзд (только число):",
        parse_mode="HTML",
        reply_markup=back_to_main_kb(),
    )
    await callback.answer()


@router.message(WithdrawStates.waiting_stars_amount)
async def process_stars_amount(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("Введите целое число, например: 250")
        return

    amount = int(raw)
    if amount < MIN_STARS_WITHDRAW:
        await message.answer(
            f"❌ Минимальная сумма вывода звёзд — <b>{MIN_STARS_WITHDRAW} Stars</b>.
"
            "Введите сумму побольше:",
            parse_mode="HTML",
        )
        return

    await state.update_data(stars_amount=amount)
    await state.set_state(WithdrawStates.waiting_stars_username)
    await message.answer(
        f"Сумма: <b>{amount} Stars</b>.
"
        "Теперь отправьте ваш @username (куда начислить звёзды):",
        parse_mode="HTML",
        reply_markup=back_to_main_kb(),
    )


@router.message(WithdrawStates.waiting_stars_username)
async def process_stars_username(message: Message, state: FSMContext, bot: Bot):
    global withdraw_counter
    username_target = (message.text or "").strip()
    if not username_target:
        await message.answer("Пожалуйста, укажите @username.")
        return

    data = await state.get_data()
    amount = data.get("stars_amount", MIN_STARS_WITHDRAW)

    wd_id = withdraw_counter
    withdraw_counter += 1
    withdrawals[wd_id] = {
        "id": wd_id,
        "user_id": message.from_user.id,
        "username": message.from_user.username or "без юзернейма",
        "type": "Telegram Stars",
        "amount": f"{amount} Stars",
        "details": username_target,
        "status": "⏳ В обработке",
        "time": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }
    await state.clear()

    await message.answer(
        f"✅ Заявка <b>#{wd_id}</b> на вывод <b>{amount} Stars</b> создана!
"
        "Ожидайте подтверждения администратора.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )

    admin_text = (
        f"🆕 <b>Заявка на вывод #{wd_id}</b>
"
        f"👤 Игрок: <code>{message.from_user.id}</code> (@{withdrawals[wd_id]['username']})
"
        f"⭐ Способ: <b>Telegram Stars</b>
"
        f"💰 Сумма: <b>{amount} Stars</b>
"
        f"📝 Получатель: {username_target}"
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                admin_text,
                parse_mode="HTML",
                reply_markup=admin_withdraw_kb(wd_id),
            )
        except Exception as e:
            logger.error(f"Не удалось отправить заявку админу {admin_id}: {e}")


@router.callback_query(F.data.startswith("wd_ok:"))
async def cb_admin_wd_ok(callback: CallbackQuery, bot: Bot):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Нет доступа", show_alert=True)
        return

    wd_id = int(callback.data.split(":")[1])
    wd = withdrawals.get(wd_id)
    if not wd:
        await callback.answer("Заявка не найдена", show_alert=True)
        return

    wd["status"] = "✅ Выплачено"
    await callback.message.edit_text(
        f"{callback.message.html_text}

<b>Статус:</b> ✅ Выплачено ({callback.from_user.id})",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            wd["user_id"],
            f"✅ Ваша заявка на вывод <b>#{wd_id}</b> ({wd['type']} — {wd['amount']}) выполнена!",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Не удалось уведомить игрока {wd['user_id']}: {e}")
    await callback.answer("Отмечено как выплачено")


@router.callback_query(F.data.startswith("wd_no:"))
async def cb_admin_wd_no(callback: CallbackQuery, bot: Bot):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Нет доступа", show_alert=True)
        return

    wd_id = int(callback.data.split(":")[1])
    wd = withdrawals.get(wd_id)
    if not wd:
        await callback.answer("Заявка не найдена", show_alert=True)
        return

    wd["status"] = "❌ Отклонено"
    await callback.message.edit_text(
        f"{callback.message.html_text}

<b>Статус:</b> ❌ Отклонено ({callback.from_user.id})",
        parse_mode="HTML",
    )
    try:
        await bot.send_message(
            wd["user_id"],
            f"❌ Ваша заявка на вывод <b>#{wd_id}</b> ({wd['type']} — {wd['amount']}) отклонена. "
            "Если есть вопросы — напишите в поддержку.",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Не удалось уведомить игрока {wd['user_id']}: {e}")
    await callback.answer("Заявка отклонена")


# ==================== ПІДТРИМКА ====================

@router.callback_query(F.data == "support_new")
async def cb_support_new(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SupportStates.waiting_ticket_text)
    await callback.message.edit_text(
        "✍️ <b>Опишите ваш вопрос</b>

"
        "Напишите одним сообщением, что произошло. "
        "Чем конкретнее — тем быстрее ответим.",
        parse_mode="HTML",
        reply_markup=back_to_main_kb(),
    )
    await callback.answer()


@router.message(SupportStates.waiting_ticket_text)
async def process_ticket(message: Message, state: FSMContext, bot: Bot):
    global ticket_counter
    text = message.text or message.caption or "[вложение]"
    t_id = ticket_counter
    ticket_counter += 1

    tickets[t_id] = {
        "id": t_id,
        "user_id": message.from_user.id,
        "text": text,
        "status": "Открыт",
    }
    await state.clear()

    await message.answer(
        f"📩 Ваше обращение <b>#{t_id}</b> передано в поддержку. Ожидайте ответа!",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )

    for admin_id in ADMIN_IDS:
        try:
            sent = await bot.send_message(
                admin_id,
                f"🎫 <b>Тикет #{t_id}</b> от <code>{message.from_user.id}</code> (@{message.from_user.username or 'без'}):

{text}

"
                "<i>Ответьте (Reply) на это сообщение, чтобы отправить ответ игроку.</i>",
                parse_mode="HTML",
            )
            admin_msg_to_user[sent.message_id] = message.from_user.id
        except Exception as e:
            logger.error(f"Ошибка отправки тикета админу {admin_id}: {e}")


@router.message(F.reply_to_message, F.from_user.id.in_(ADMIN_IDS))
async def admin_reply(message: Message, bot: Bot):
    replied_id = message.reply_to_message.message_id
    target_user_id = admin_msg_to_user.get(replied_id)
    if not target_user_id:
        return
    try:
        await bot.send_message(
            target_user_id,
            f"💬 <b>Ответ поддержки:</b>

{message.text}",
            parse_mode="HTML",
        )
        await message.answer("✅ Ответ отправлен пользователю.")
    except Exception as e:
        await message.answer(f"Ошибка отправки: {e}")


@router.callback_query(F.data == "my_tickets")
async def cb_my_tickets(callback: CallbackQuery):
    uid = callback.from_user.id
    user_wds = [w for w in withdrawals.values() if w["user_id"] == uid]
    user_ts = [t for t in tickets.values() if t["user_id"] == uid]

    lines = []
    if user_wds:
        lines.append("<b>Ваши заявки на вывод:</b>")
        for w in user_wds[-5:]:
            lines.append(f"• #{w['id']} — {w['type']} ({w['amount']}) — {w['status']}")
    if user_ts:
        lines.append("
<b>Ваши обращения:</b>")
        for t in user_ts[-5:]:
            lines.append(f"• #{t['id']} — {t['status']}")

    text = "
".join(lines) if lines else "У вас пока нет активных заявок."
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_main_kb())
    await callback.answer()


# ==================== HEALTH CHECK ДЛЯ RENDER ====================

async def handle_health(request):
    return web.Response(text="OK")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_health)
    app.router.add_get("/health", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info(f"Health-check server started on port {PORT}")


async def main():
    if not BOT_TOKEN:
        raise ValueError("Не задана переменная окружения SUPPORT_BOT_TOKEN или BOT_TOKEN!")

    await start_web_server()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Bot polling started...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
