import asyncio
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

BOT_TOKEN = os.getenv("BOT_TOKEN") or "9206516842:AAEtcvmMN6E1cuIo364mz7hPWp17pI9KAcQ"
WEBAPP_URL = "https://mykhailobogdan507-coder.github.io/anmi-tap-/"
SUPPORT_BOT_USERNAME = "Anmihelpbot"
STARS_PRICE = 10  # Ціна пакета в Telegram Stars (XTR)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚀 Заходи на AnMi",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"💳 Оплата ({STARS_PRICE} Stars)",
                    callback_data="open_pay",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❓ Допомога",
                    callback_data="cmd_help",
                ),
                InlineKeyboardButton(
                    text="💬 Підтримка",
                    url=f"https://t.me/{SUPPORT_BOT_USERNAME}",
                ),
            ],
        ]
    )


async def send_pay_invoice(chat_id: int) -> None:
    await bot.send_invoice(
        chat_id=chat_id,
        title="AnMi Tap — поповнення",
        description="Підтримка проєкту та бонус в AnMi Tap",
        payload="anmi_stars_pack_1",
        currency="XTR",
        prices=[LabeledPrice(label="Пакет Stars", amount=STARS_PRICE)],
    )


HELP_TEXT = (
    "🎮 <b>Як грати в AnMi Tap:</b>

"
    "1. <b>Запуск:</b> натисни <b>«Заходи на AnMi»</b> або відкрий меню біля поля вводу.
"
    "2. <b>Оплата:</b> використай <b>/pay</b> або кнопку <b>«Оплата»</b> (Telegram Stars).
"
    "3. <b>Підтримка:</b> напиши в <b>@Anmihelpbot</b> — відповідаємо в порядку черги.
"
    "4. <b>Команди:</b> /start — меню, /help — інструкція, /pay — оплата."
)


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Вітаю в <b>AnMi Tap</b>! Обирай дію нижче:",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        HELP_TEXT,
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(Command("pay"))
async def cmd_pay(message: Message) -> None:
    await send_pay_invoice(message.chat.id)


@dp.callback_query(F.data == "cmd_help")
async def cb_help(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            HELP_TEXT,
            parse_mode="HTML",
            reply_markup=main_keyboard(),
        )


@dp.callback_query(F.data == "open_pay")
async def cb_open_pay(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await send_pay_invoice(callback.message.chat.id)


@dp.pre_checkout_query()
async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery) -> None:
    await pre_checkout_query.answer(ok=True)


@dp.message(F.successful_payment)
async def on_successful_payment(message: Message) -> None:
    amount = (
        message.successful_payment.total_amount
        if message.successful_payment
        else STARS_PRICE
    )
    await message.answer(
        f"Оплата пройшла: <b>{amount} Stars</b>. Дякуємо за підтримку AnMi!",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
