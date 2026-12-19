import asyncio
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

SUPPORT_BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN") or os.getenv("BOT_TOKEN")
ADMIN_IDS = {7587884159, 6160816946}
PORT = int(os.getenv("PORT", "10001"))

# Ожидание описания проблемы от пользователя: user_id -> topic_label
WAITING_TICKET: dict[int, str] = {}
# История обращений: user_id -> list[dict]
USER_TICKETS: dict[int, list[dict]] = {}
# Маппинг пересланного сообщения админу -> user_id
FORWARDED_TO_USER: dict[tuple[int, int], int] = {}
NEXT_TICKET_ID = 1

CATEGORIES: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "withdraw": (
        "💳 <b>Вывод денег</b>\n\nВыберите, что ближе к вашему случаю.",
        [
            ("Когда придёт выплата", "faq:wd_eta"),
            ("Заявку отклонили или отменили", "faq:wd_rejected"),
            ("Не получается вывести", "faq:wd_failed"),
            ("Часть баланса не выводится", "faq:wd_partial"),
            ("Деньги ушли, но не пришли на карту", "faq:wd_missing"),
            ("Деньги заморожены", "faq:wd_frozen"),
            ("↩️ Моей темы здесь нет", "ask:Вывод денег (другое)"),
        ],
    ),
    "deposit": (
        "💰 <b>Пополнение</b>\n\nВыберите тему вопроса по пополнению или Stars.",
        [
            ("Не зачислились Stars / баланс", "faq:dep_missing"),
            ("Ошибка при оплате", "faq:dep_error"),
            ("↩️ Моей темы здесь нет", "ask:Пополнение (другое)"),
        ],
    ),
    "tasks": (
        "✅ <b>Задания и этапы</b>\n\nВыберите ваш случай.",
        [
            ("Задание не засчиталось", "faq:task_not_counted"),
            ("Не открывается следующий этап", "faq:task_stage"),
            ("↩️ Моей темы здесь нет", "ask:Задания и этапы (другое)"),
        ],
    ),
    "gifts": (
        "🎁 <b>Подарки и инвентарь</b>\n\nВыберите тему по инвентарю.",
        [
            ("Пропал подарок из инвентаря", "faq:gift_missing"),
            ("Как активировать или продать подарок", "faq:gift_use"),
            ("↩️ Моей темы здесь нет", "ask:Подарки и инвентарь (другое)"),
        ],
    ),
    "cases": (
        "📦 <b>Кейсы и батлы</b>\n\nВыберите тему.",
        [
            ("Кейс открылся с ошибкой", "faq:case_error"),
            ("Результат батла не обновился", "faq:battle_sync"),
            ("↩️ Моей темы здесь нет", "ask:Кейсы и батлы (другое)"),
        ],
    ),
    "referrals": (
        "👥 <b>Друзья и рефералы</b>\n\nВыберите, что ближе к вашему случаю.",
        [
            ("Друг не засчитался", "faq:ref_missing"),
            ("Друзья не подошли", "faq:ref_rules"),
            ("Сколько платят за друга", "faq:ref_reward"),
            ("↩️ Моей темы здесь нет", "ask:Друзья и рефералы (другое)"),
        ],
    ),
    "bonus": (
        "🎉 <b>Бонусы и акции</b>\n\nВыберите тему.",
        [
            ("Не пришёл промокод / бонус", "faq:bonus_missing"),
            ("Условия акции", "faq:bonus_terms"),
            ("↩️ Моей темы здесь нет", "ask:Бонусы и акции (другое)"),
        ],
    ),
    "games": (
        "🎲 <b>Игры и баланс</b>\n\nВыберите тему.",
        [
            ("Расхождение баланса в AnMi Tap", "faq:game_balance"),
            ("Завис кликер / мини-приложение", "faq:game_freeze"),
            ("↩️ Моей темы здесь нет", "ask:Игры и баланс (другое)"),
        ],
    ),
    "account": (
        "⚙️ <b>Аккаунт и другое</b>\n\nВыберите, что ближе к вашему случаю.",
        [
            ("Приложение не открывается", "faq:acc_open"),
            ("Аккаунт заблокирован", "faq:acc_blocked"),
            ("Пишет, что страна не подходит", "faq:acc_region"),
            ("Канал, чат и ограничения в чате", "faq:acc_chat"),
            ("Удалить аккаунт или сменить карту", "faq:acc_delete"),
            ("Реклама и сотрудничество", "faq:acc_ads"),
            ("Как это работает", "faq:acc_how"),
            ("↩️ Моей темы здесь нет", "ask:Аккаунт и другое (другое)"),
        ],
    ),
}

FAQ_ANSWERS: dict[str, tuple[str, str]] = {
    "wd_eta": (
        "Ваши заявки на вывод",
        "Заявок на вывод за последние дни у вас нет.\n\n"
        "Вывести средства можно в приложении: «Кошелёк» → «Вывести». "
        "Когда заявка будет обработана, бот пришлёт уведомление.",
    ),
    "wd_rejected": (
        "Заявку отклонили или отменили",
        "Проверьте причину отмены в истории заявок и корректность реквизитов. "
        "Если отмена ошибочная — нажмите «Не помогло — написать в поддержку» и укажите номер заявки.",
    ),
    "wd_failed": (
        "Лимит и условия вывода",
        "Проверьте минимальный порог, активные ограничения и статус проверки в кошельке. "
        "Не нужно повторно пополнять счёт «для проверки» — оператор проверит статус по обращению.",
    ),
    "wd_partial": (
        "Часть средств недоступна к выводу",
        "Сверьте общий баланс и сумму «Доступно к выводу» в кошельке. "
        "Подарки в инвентаре и заблокированные бонусы учитываются отдельно.\n\n"
        "Напишите точное сообщение формы, способ вывода, время и сумму.",
    ),
    "wd_missing": (
        "Деньги ушли, но не пришли",
        "За последние дни выплаченных заявок по вашему обращению не зафиксировано.\n\n"
        "Если статус «В обработке», дождитесь завершения проверки или приложите скриншот чека через кнопку ниже.",
    ),
    "wd_frozen": (
        "Проверка баланса",
        "Заморозки на вашем балансе нет, если иное не указано в окне вывода. "
        "Если кнопка вывода не работает — напишите, что именно показывает приложение.",
    ),
    "dep_missing": (
        "Пополнение не зачислилось",
        "Перезапустите AnMi Tap и проверьте историю транзакций. Если прошло больше 15 минут — отправьте скриншот оплаты.",
    ),
    "dep_error": (
        "Ошибка при оплате",
        "Проверьте баланс Telegram Stars и стабильность соединения. При повторе ошибки опишите шаг, на котором сбой.",
    ),
    "task_not_counted": (
        "Задание не засчиталось",
        "Убедитесь, что выполнены все условия задания и вы вернулись в мини-приложение после проверки.",
    ),
    "task_stage": (
        "Этапы заданий",
        "Следующий этап открывается после подтверждения предыдущего. Если зависло — отправьте скриншот экрана заданий.",
    ),
    "gift_missing": (
        "Инвентарь и подарки",
        "Проверьте фильтры в инвентаре и обновите страницу. Если предмет пропал после обмена — опишите детали.",
    ),
    "gift_use": (
        "Использование подарков",
        "Цена подарка в каталоге не всегда равна сумме прямого вывода — смотрите условия в карточке предмета.",
    ),
    "case_error": (
        "Кейсы",
        "Если анимация прервалась, награда всё равно должна попасть в баланс или инвентарь. Сверьте историю.",
    ),
    "battle_sync": (
        "Батлы",
        "Результаты батла обновляются после завершения раунда. Прикрепите ID матча, если данные не сошлись.",
    ),
    "ref_missing": (
        "Рефералы",
        "Друг должен перейти по вашей ссылке и выполнить условия активации. Если не засчитался — напишите его ID/username.",
    ),
    "ref_rules": (
        "Условия рефералов",
        "Повторные регистрации с одного устройства или невыполненные шаги могут не учитываться системой.",
    ),
    "ref_reward": (
        "Награды за друзей",
        "Актуальный размер бонуса указан в разделе «Друзья» внутри AnMi Tap.",
    ),
    "bonus_missing": (
        "Бонусы и акции",
        "Проверьте срок действия акции и лимит активаций. Если промокод валиден — передайте его оператору.",
    ),
    "bonus_terms": (
        "Правила акций",
        "Условия начисления и активации указаны в карточке конкретной акции.",
    ),
    "game_balance": (
        "Синхронизация баланса",
        "Закройте мини-приложение и откройте заново. Если расхождение сохраняется — отправьте скриншот.",
    ),
    "game_freeze": (
        "Работа мини-приложения",
        "Очистите кэш Telegram или проверьте доступность страницы AnMi Tap. При сбое приложите скриншот.",
    ),
    "acc_open": (
        "Приложение не открывается",
        "Перезапустите Telegram, проверьте доступ к странице AnMi Tap и очистите кэш мини-приложения. "
        "Если ошибка повторяется — приложите скриншот через кнопку ниже.",
    ),
    "acc_blocked": (
        "Аккаунт заблокирован",
        "Ограничения могли сработать автоматически. Опишите ситуацию одним сообщением и укажите ваш ID — оператор проверит статус.",
    ),
    "acc_region": (
        "Ограничение по стране",
        "Проверьте настройки сети/VPN и актуальность ссылки мини-приложения. Если доступ всё равно закрыт — отправьте скриншот экрана.",
    ),
    "acc_chat": (
        "Канал, чат и ограничения в чате",
        "Проверьте правила сообщества и срок временного мута. Если ограничение ошибочное — укажите ссылку на чат или скриншот.",
    ),
    "acc_delete": (
        "Удаление аккаунта или смена реквизитов",
        "Напишите одним сообщением, что именно нужно изменить или удалить, и подтвердите запрос со своего аккаунта.",
    ),
    "acc_ads": (
        "Реклама и сотрудничество",
        "Кратко опишите формат размещения, сроки и бюджет — мы передадим запрос ответственным администраторам.",
    ),
    "acc_how": (
        "Как это работает",
        "Откройте AnMi Tap через меню или кнопку запуска, выполняйте активности, а для оплаты используйте /pay. "
        "По любым сбоям можно написать оператору.",
    ),
}

FAQ_BACK_CAT: dict[str, str] = {
    "wd_": "withdraw",
    "dep_": "deposit",
    "task_": "tasks",
    "gift_": "gifts",
    "case_": "cases",
    "battle_": "cases",
    "ref_": "referrals",
    "bonus_": "bonus",
    "game_": "games",
    "acc_": "account",
}


def get_back_cb(faq_key: str) -> str:
    for prefix, cat_key in FAQ_BACK_CAT.items():
        if faq_key.startswith(prefix):
            return f"cat:{cat_key}"
    return "menu:main"


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💳 Вывод денег", callback_data="cat:withdraw")],
            [InlineKeyboardButton(text="💰 Пополнение", callback_data="cat:deposit")],
            [InlineKeyboardButton(text="✅ Задания и этапы", callback_data="cat:tasks")],
            [InlineKeyboardButton(text="🎁 Подарки и инвентарь", callback_data="cat:gifts")],
            [InlineKeyboardButton(text="📦 Кейсы и батлы", callback_data="cat:cases")],
            [InlineKeyboardButton(text="👥 Друзья и рефералы", callback_data="cat:referrals")],
            [InlineKeyboardButton(text="🎉 Бонусы и акции", callback_data="cat:bonus")],
            [InlineKeyboardButton(text="🎲 Игры и баланс", callback_data="cat:games")],
            [InlineKeyboardButton(text="⚙️ Аккаунт и другое", callback_data="cat:account")],
            [InlineKeyboardButton(text="💬 Другой вопрос", callback_data="ask:Другой вопрос")],
            [InlineKeyboardButton(text="📋 Мои обращения", callback_data="my_tickets")],
        ]
    )


def category_kb(cat_key: str) -> InlineKeyboardMarkup:
    _, items = CATEGORIES[cat_key]
    rows = [[InlineKeyboardButton(text=title, callback_data=cb)] for title, cb in items]
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def faq_action_kb(topic_label: str, back_cb: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Вопрос решён, спасибо", callback_data="resolved")],
            [
                InlineKeyboardButton(
                    text="❌ Не помогло — написать в поддержку",
                    callback_data=f"ask:{topic_label[:50]}",
                )
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data=back_cb)],
        ]
    )


def back_main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="menu:main")]]
    )


async def cmd_start(message: Message) -> None:
    if message.from_user:
        WAITING_TICKET.pop(message.from_user.id, None)
    await message.answer(
        "👋 Это поддержка <b>AnMi Tap</b>. Выберите, о чём вопрос.\n\n"
        "Обращение можно оставить в любое время — ответит свободный оператор.",
        reply_markup=main_menu_kb(),
    )


async def on_callback(callback: CallbackQuery) -> None:
    data = callback.data or ""
    user = callback.from_user
    if not callback.message or not user:
        return

    await callback.answer()

    if data == "menu:main":
        WAITING_TICKET.pop(user.id, None)
        await callback.message.edit_text(
            "👋 Это поддержка <b>AnMi Tap</b>. Выберите, о чём вопрос.",
            reply_markup=main_menu_kb(),
        )
        return

    if data.startswith("cat:"):
        cat_key = data.split(":", 1)[1]
        if cat_key in CATEGORIES:
            title, _ = CATEGORIES[cat_key]
            await callback.message.edit_text(title, reply_markup=category_kb(cat_key))
        return

    if data.startswith("faq:"):
        faq_key = data.split(":", 1)[1]
        if faq_key in FAQ_ANSWERS:
            heading, body = FAQ_ANSWERS[faq_key]
            back_cb = get_back_cb(faq_key)
            await callback.message.edit_text(
                f"<b>{heading}</b>\n\n{body}",
                reply_markup=faq_action_kb(heading, back_cb),
            )
        return

    if data == "resolved":
        WAITING_TICKET.pop(user.id, None)
        await callback.message.edit_text(
            "✅ Рады помочь! Если появятся новые вопросы — нажмите /start.",
            reply_markup=back_main_kb(),
        )
        return

    if data.startswith("ask:"):
        topic = data.split(":", 1)[1]
        WAITING_TICKET[user.id] = topic
        await callback.message.answer(
            f"✍️ <b>Опишите вопрос</b> ({topic})\n\n"
            "Напишите одним сообщением, что произошло. Есть скриншот — пришлите его этим же сообщением.\n\n"
            "Чем конкретнее, тем быстрее ответим: номер заявки, сумма, время.",
            reply_markup=back_main_kb(),
        )
        return

    if data == "my_tickets":
        tickets = USER_TICKETS.get(user.id, [])
        if not tickets:
            text = "📋 <b>Мои обращения</b>\n\nУ вас пока нет отправленных обращений."
        else:
            lines = ["📋 <b>Мои обращения</b>\n"]
            for t in tickets[-10:]:
                lines.append(f"• #{t['id']} — {t['topic']} ({t['status']})")
            text = "\n".join(lines)
        await callback.message.edit_text(text, reply_markup=back_main_kb())


async def on_message(message: Message) -> None:
    user = message.from_user
    if not user:
        return

    # Ответ админа на пересланное сообщение пользователя
    if (
        user.id in ADMIN_IDS
        and message.reply_to_message
        and (message.chat.id, message.reply_to_message.message_id) in FORWARDED_TO_USER
    ):
        target_user_id = FORWARDED_TO_USER[(message.chat.id, message.reply_to_message.message_id)]
        reply_text = message.text or message.caption or "Оператор ответил на ваше обращение."
        await message.bot.send_message(
            target_user_id,
            f"💬 <b>Ответ поддержки AnMi Tap:</b>\n\n{reply_text}",
        )
        for t in reversed(USER_TICKETS.get(target_user_id, [])):
            if t["status"] == "Открыто":
                t["status"] = "Отвечено"
                break
        await message.answer(f"✅ Ответ отправлен пользователю <code>{target_user_id}</code>.")
        return

    if user.id in ADMIN_IDS:
        return

    global NEXT_TICKET_ID
    topic = WAITING_TICKET.pop(user.id, "Прямое обращение")
    ticket_id = NEXT_TICKET_ID
    NEXT_TICKET_ID += 1

    USER_TICKETS.setdefault(user.id, []).append(
        {"id": ticket_id, "topic": topic, "status": "Открыто"}
    )

    tag = f"@{user.username}" if user.username else f"id={user.id}"
    header = (
        f"📩 <b>Обращение #{ticket_id}</b>\n"
        f"Тема: <b>{topic}</b>\n"
        f"От: {tag} (<code>{user.id}</code>)\n"
        "<i>Ответьте Reply на пересланное сообщение ниже, чтобы ответить пользователю.</i>"
    )

    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(admin_id, header)
            copied = await message.copy_to(chat_id=admin_id)
            FORWARDED_TO_USER[(admin_id, copied.message_id)] = user.id
        except Exception as err:
            print(f"[WARN] Не удалось доставить обращение админу {admin_id}: {err}")

    await message.answer(
        f"✅ Обращение <b>#{ticket_id}</b> принято! Ожидайте ответ оператора.",
        reply_markup=main_menu_kb(),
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
    if not SUPPORT_BOT_TOKEN:
        raise RuntimeError("Не задана переменная SUPPORT_BOT_TOKEN (или BOT_TOKEN)")

    bot = Bot(
        token=SUPPORT_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    dp.message.register(cmd_start, Command("start"))
    dp.callback_query.register(on_callback)
    dp.message.register(on_message)

    runner = await start_web_server()
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
