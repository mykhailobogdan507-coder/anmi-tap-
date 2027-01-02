import asyncio, json, os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

TOKEN = os.environ["BOT_TOKEN"]          # токен бота AnMi
URL = os.environ["WEBAPP_URL"]           # https-посилання на гру
HOUR = 10                                # година розсилки за Києвом
FILE = "users.json"

def load():
    try:
        with open(FILE) as f: return set(json.load(f))
    except Exception: return set()
users = load()
def save():
    with open(FILE, "w") as f: json.dump(list(users), f)

def kb(text):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, web_app=WebAppInfo(url=URL))]])

dp = Dispatcher()

@dp.message(CommandStart())
async def start(m: Message):
    users.add(m.chat.id); save()
    await m.answer("Привет! Это AnMi 🔴\n\nКейсы с подарками, апгрейд и игры прямо в Telegram.\n"
                   "Жми «Играть», чтобы открыть.\n\n18+\nОтключить напоминания: /stop", reply_markup=kb("🎮 Играть"))

@dp.message(lambda m: m.text == "/stop")
async def stop(m: Message):
    users.discard(m.chat.id); save()
    await m.answer("Напоминания отключены. Включить снова: /start")

async def daily(bot):
    tz = ZoneInfo("Europe/Kyiv")
    while True:
        now = datetime.now(tz)
        nxt = now.replace(hour=HOUR, minute=0, second=0, microsecond=0)
        if nxt <= now: nxt += timedelta(days=1)
        await asyncio.sleep((nxt - now).total_seconds())
        for uid in list(users):
            try:
                await bot.send_message(uid, "🎯 Новые задания уже ждут!\n⚡ Энергия восстановилась.", reply_markup=kb("🎯 Открыть задания"))
            except TelegramForbiddenError:
                users.discard(uid); save()
            except Exception as e:
                print(uid, e)
            await asyncio.sleep(0.1)

async def main():
    app = web.Application(); app.router.add_get("/", lambda r: web.Response(text="ok"))
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "10000"))).start()
    bot = Bot(TOKEN)
    task = asyncio.create_task(daily(bot))
    await dp.start_polling(bot)

asyncio.run(main())
