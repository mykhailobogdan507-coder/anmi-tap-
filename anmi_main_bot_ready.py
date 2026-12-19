import asyncio
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
MINI_APP_URL = "https://mykhailobogdan507-coder.github.io/anmi-tap-/"
SUPPORT_USERNAME = "@Anmihelpbot"
ADMIN_ID = 7587884159
PORT = int(os.getenv("PORT", "10000"))

HELP_TEXT = """🎮 <b>Как играть в AnMi Tap:</b>

1. <b>Запуск:</b> нажми <b>«Заходи на AnMi»</b> или открой меню возле поля ввода.
2. <b>Оплата:</b> используй <b>/pay</b> или кнопку <b>«Оплата»</b> (Telegram Stars).
3. <b>Поддержка:</b> напиши в <b>@Anmihelpbot</b> — отвечаем в порядке очереди.
4. <b>Команды:</b> /start — меню, /help — инструкция, /pay — оплата."""


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚀 Заходи на AnMi",
                    web_app=WebAppInfo(url=MINI_APP_URL),
                )
            ],
            [
                InlineKeyboardButton(text="⭐ Оплата (50 Stars)", callback_data="pay_stars"),
                InlineKeyboardButton(text="❓ Помощь", callback_data="show_help"),
            ],
            [
                InlineKeyboardButton(
                    text="💬 Поддержка",
                    url=f"https://t.me/{SUPPORT_USERNAME.lstrip('@')}",
                )
            ],
        ]
    )


async def send_stars_invoice(message: Message) -> None:
    await message.answer_invoice(
        title="AnMi Tap — Буст / Пакет",
        description="Покупка цифрового пакета в AnMi Tap за Telegram Stars.",
        payload="anmi_pack_50",
        currency="XTR",
        prices=[LabeledPrice(label="Пакет AnMi Tap", amount=50)],
    )


async def cmd_start(message: Message) -> None:
    await message.answer(
        "👋 Привет! Это <b>AnMi Tap</b>. Выбирай действие ниже:",
        reply_markup=main_keyboard(),
    )


async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, reply_markup=main_keyboard())


async def cmd_pay(message: Message) -> None:
    await send_stars_invoice(message)


async def on_pay_button(callback) -> None:
    await callback.answer()
    if callback.message:
        await send_stars_invoice(callback.message)


async def on_help_button(callback) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.answer(HELP_TEXT, reply_markup=main_keyboard())


async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery) -> None:
    await pre_checkout_query.answer(ok=True)


async def on_successful_payment(message: Message) -> None:
    payment = message.successful_payment
    total = payment.total_amount if payment else 0
    await message.answer(
        f"✅ Оплата прошла успешно ({total} Stars)! Спасибо за поддержку AnMi Tap."
    )
    if message.from_user:
        await message.bot.send_message(
            ADMIN_ID,
            f"⭐ Новая оплата: user_id={message.from_user.id}, сумма={total} XTR",
        )


async def handle_health(request: web.Request) -> web.Response:
    return web.Response(text="OK")


async def start_web_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/", handle_health)
    app.router.add_get("/health", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    return runner


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Не задана переменная окружения BOT_TOKEN")

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    dp.message.register(cmd_start, Command("start"))
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_pay, Command("pay"))
    dp.callback_query.register(on_pay_button, F.data == "pay_stars")
    dp.callback_query.register(on_help_button, F.data == "show_help")
    dp.pre_checkout_query.register(on_pre_checkout)
    dp.message.register(on_successful_payment, F.successful_payment)

    runner = await start_web_server()
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
    
