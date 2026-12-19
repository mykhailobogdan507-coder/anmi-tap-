import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
WEBAPP_URL = "https://mykhailobogdan507-coder.github.io/anmi-tap-/"
BOT_USERNAME = "AnMitupbot"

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
                    text="💳 Оплата",
                    url=f"https://t.me/{BOT_USERNAME}?start=donate",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❓ Допомога",
                    callback_data="cmd_help",
                )
            ],
        ]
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
        "<b>Допомога AnMi Tap:</b>
"
        "• <b>Заходи на AnMi</b> — відкрити Mini App
"
        "• <b>Оплата</b> — поповнення балансу / донат
"
        "• /start — головне меню",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.callback_query(F.data == "cmd_help")
async def cb_help(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "<b>Допомога AnMi Tap:</b>
"
            "• <b>Заходи на AnMi</b> — відкрити Mini App
"
            "• <b>Оплата</b> — поповнення балансу / донат
"
            "• /start — головне меню",
            parse_mode="HTML",
            reply_markup=main_keyboard(),
        )


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
