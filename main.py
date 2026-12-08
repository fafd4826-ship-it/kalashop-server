import asyncio
import socket
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, LabeledPrice, PreCheckoutQuery
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from catalog import CATALOG, start_scheduler, refresh
from config import BOT_TOKEN, WEBAPP_URL, ADMIN_ID
from db import get_user, update_balance, add_purchase, get_user_purchases, create_promo, use_promo, get_all_users, add_referral, save_username, get_all_users_with_names, get_all_purchases
from lolz import fast_buy, get_telegram_code, get_lolz_balance, get_telegram_code_by_phone, get_item_info, get_qr_login
import uvicorn
from fastapi.middleware.cors import CORSMiddleware

# Фикс для IPv6
orig_getaddrinfo = socket.getaddrinfo
def getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
    return orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = getaddrinfo_ipv4

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error": "server_error", "msg": str(exc)})

@app.get("/api/ping")
async def api_ping(): return {"status": "ok"}

@app.get("/api/catalog")
async def api_catalog(category: str = "all", country: str = None, q: str = None):
    items = CATALOG
    if category == "new": items = [i for i in items if i["age_days"] < 30]
    elif category == "aged": items = [i for i in items if i["age_days"] >= 30]
    elif category == "premium": items = [i for i in items if i["is_premium"] and i["premium_days"] >= 1]
    if country: items = [i for i in items if country.lower() in (i["country"] or "").lower() or country in (i["phone_prefix"] or "")]
    if q: items = [i for i in items if q.lower() in (i["description"] or "").lower()]
    return {"items": items}

@app.post("/api/buy")
async def api_buy(request: Request):
    try:
        data = await request.json()
        user_id = data.get("user_id")
        item_id = int(data.get("item_id"))
        price = int(data.get("price"))
        username = data.get("username", "unknown")
    except:
        return {"error": "invalid_data", "msg": "Неверный формат данных"}
    
    user = get_user(user_id)
    if user.get("balance", 0) < price:
        return {"error": "no_money", "msg": f"Недостаточно средств. Ваш баланс: {user.get('balance', 0)} ⭐."}
    
    item = next((i for i in CATALOG if i["item_id"] == item_id), None)
    if not item: return {"error": "not_found", "msg": "Аккаунт уже продан"}

    update_balance(user_id, -price)
    asyncio.create_task(process_buy(user_id, item_id, price, item["price_rub"], username))
    return {"success": True, "status": "processing"}

async def process_buy(user_id, item_id, price, price_rub, username):
    try:
        lolz_balance = await get_lolz_balance()
        if lolz_balance < price_rub:
            update_balance(user_id, price)
            await bot.send_message(user_id, f"❌ <b>Аккаунт временно недоступен!</b>\nПопробуйте выбрать другой аккаунт.\n\n⭐ {price} звезд возвращены на ваш баланс.", parse_mode="HTML")
            return

        await bot.send_message(user_id, f"⏳ <b>Покупаю аккаунт...</b>\nID: {item_id}. Подождите.", parse_mode="HTML")
        await asyncio.wait_for(fast_buy(item_id, price_rub), timeout=15.0)
        
        phone = "Неизвестно"
        try:
            item_info = await asyncio.wait_for(get_item_info(item_id), timeout=5.0)
            if item_info:
                phone = item_info.get("telegram_phone") or item_info.get("phone") or item_info.get("login") or "Скрыт"
        except: pass

        add_purchase(user_id, username, item_id, price, phone)
        save_username(user_id, username)

        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📩 Получить QR-код", callback_data=f"getcode_{item_id}")]])
        await bot.send_message(user_id, f"✅ <b>Аккаунт успешно куплен!</b>\n\n📱 Номер: <code>{phone}</code>\n\nНажмите кнопку ниже, чтобы сгенерировать QR-код для входа.", reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        update_balance(user_id, price)
        await bot.send_message(user_id, f"❌ ОШИБКА Lolzteam: {str(e)}\n\n⭐ {price} звезд возвращены на ваш баланс.")

@dp.callback_query(F.data.startswith("getcode_"))
async def process_get_code(call: types.CallbackQuery):
    await call.answer("Генерирую QR-код...")
    item_id = int(call.data.split("_")[1])
    
    old_text = call.message.html_text
    if "<b>Код:</b>" in old_text:
        old_text = old_text.split("<b>Код:</b>")[0].strip()
    
    try: await call.message.edit_text(f"{old_text}\n\n⏳ <b>Генерирую QR-код для входа...</b>", parse_mode="HTML")
    except: pass
    
    result = await get_qr_login(item_id)
    
    if "error" in result:
        new_text = f"{old_text}\n\n<b>Ошибка:</b> <code>{result['error']}</code>"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Попробовать еще раз", callback_data=f"getcode_{item_id}")]])
        try: await call.message.edit_text(new_text, reply_markup=kb, parse_mode="HTML")
        except: pass
    else:
        login_url = result["url"]
        qr_image = result["qr_image"]
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Войти в аккаунт", url=login_url)],
            [InlineKeyboardButton(text="🔄 Запросить новый QR", callback_data=f"getcode_{item_id}")]
        ])
        
        await call.message.answer_photo(
            photo=qr_image,
            caption=f"📸 <b>Вход по QR-коду</b>\n\n"
                    f"1. Нажми на кнопку <b>«🚀 Войти в аккаунт»</b> под этим сообщением (Telegram сам откроет окно подтверждения).\n"
                    f"2. Или открой Telegram -> Настройки -> Устройства -> Подключить устройство и отсканируй этот QR.\n\n"
                    f"<i>Если QR-код не сработал, нажми «Запросить новый QR».</i>",
            reply_markup=kb,
            parse_mode="HTML"
        )
        try: await call.message.delete()
        except: pass

@app.on_event("startup")
async def on_start():
    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(refresh())
    start_scheduler()
    asyncio.create_task(dp.start_polling(bot))
    class UserState(StatesGroup):
    waiting_deposit = State()
    waiting_promo_code = State()
    admin_test_id = State()
    admin_test_phone = State()
    admin_promo_code = State()
    admin_promo_amount = State()
    admin_promo_uses = State()
    admin_broadcast = State()

CHANNEL_ID = "@otzivikalasovshkogo"

async def check_subscription(user_id: int):
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        if member.status in ["creator", "administrator", "member"]:
            return True
        return False
    except:
        return False

def get_main_kb(user_id):
    kb = [
        [KeyboardButton(text="🛒 Каталог", web_app=WebAppInfo(url=WEBAPP_URL))],
        [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="🎟 Промокоды")],
        [KeyboardButton(text="📜 Правила"), KeyboardButton(text="🆘 Поддержка")]
    ]
    if user_id == ADMIN_ID: kb.append([KeyboardButton(text="👑 Админка")])
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=kb)

@dp.message(CommandStart())
async def start(m: types.Message):
    is_subscribed = await check_subscription(m.from_user.id)
    if not is_subscribed:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Перейти на канал", url="https://t.me/otzivikalasovshkogo")],
            [InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")]
        ])
        await m.answer("📢 <b>Для использования бота подпишитесь на канал:</b>\n@otzivikalasovshkogo", reply_markup=kb, parse_mode="HTML")
        return

    args = m.text.split()
    if len(args) > 1 and args[1].startswith("ref"):
        referrer_id = args[1].replace("ref", "")
        user = get_user(m.from_user.id)
        if not user.get("referred_by") and str(m.from_user.id) != referrer_id:
            add_referral(m.from_user.id, referrer_id)

    get_user(m.from_user.id)
    if m.from_user.username:
        save_username(m.from_user.id, m.from_user.username)
        
    text = "👋 <b>Добро пожаловать в магазин аккаунтов от Калашовского!</b>"
    photo_url = "https://raw.githubusercontent.com/fafd4826-ship-it/kalashop-web/main/IMG_20261125_234930_839.jpg"
    await m.answer_photo(photo=photo_url, caption=text, reply_markup=get_main_kb(m.from_user.id), parse_mode="HTML")

@dp.callback_query(F.data == "check_sub")
async def check_sub_callback(call: types.CallbackQuery):
    is_subscribed = await check_subscription(call.from_user.id)
    if is_subscribed:
        await call.message.delete()
        get_user(call.from_user.id)
        text = "👋 <b>Добро пожаловать в магазин аккаунтов от Калашовского!</b>"
        photo_url = "https://raw.githubusercontent.com/fafd4826-ship-it/kalashop-web/main/IMG_20261125_234930_839.jpg"
        await call.message.answer_photo(photo=photo_url, caption=text, reply_markup=get_main_kb(call.from_user.id), parse_mode="HTML")
    else:
        await call.answer("❌ Вы еще не подписались на канал!", show_alert=True)

@dp.message(F.text == "👤 Профиль")
async def profile(m: types.Message):
    user = get_user(m.from_user.id)
    ref_link = f"https://t.me/{(await bot.get_me()).username}?start=ref{m.from_user.id}"
    ref_count = len(user.get("referrals", []))
    ref_earnings = user.get("referral_earnings", 0)
    text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{m.from_user.id}</code>\n"
        f"👤 Юзернейм: @{m.from_user.username or 'нет'}\n"
        f"💳 Баланс: <b>{user.get('balance', 0)} ⭐</b>\n\n"
        f"🔗 <b>Ваша реф. ссылка:</b>\n<code>{ref_link}</code>\n"
        f"👥 Приглашено: {ref_count} чел.\n"
        f"💰 Заработано с рефералов: <b>{ref_earnings} ⭐</b>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Пополнить баланс", callback_data="deposit")],
        [InlineKeyboardButton(text="📦 Мои аккаунты", callback_data="my_accounts")]
    ])
    await m.answer(text, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "deposit")
async def deposit_start(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(UserState.waiting_deposit) 
    await call.message.answer("Введите сумму пополнения в звездах (например, 100):")
    await call.answer()

@dp.message(UserState.waiting_deposit)
async def process_deposit_amount(m: types.Message, state: FSMContext):
    try:
        amount = int(m.text)
        if amount < 1: raise ValueError
        await state.clear()
        await bot.send_invoice(
            chat_id=m.chat.id, title="Пополнение баланса",
            description=f"Пополнение на {amount} Stars",
            payload=f"dep_{amount}", provider_token="", currency="XTR", 
            prices=[LabeledPrice(label="Пополнение", amount=amount)]
        )
    except:
        await m.answer("Введите корректное число больше 0.")

@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery): 
    await bot.answer_pre_checkout_query(query.id, ok=True)

@dp.message(F.successful_payment)
async def success_pay(m: types.Message):
    amount = m.successful_payment.total_amount
    update_balance(m.from_user.id, amount)
    await m.answer(f"✅ Баланс успешно пополнен на {amount} ⭐", reply_markup=get_main_kb(m.from_user.id))

@dp.callback_query(F.data == "my_accounts")
async def my_accounts(call: types.CallbackQuery):
    purchases = get_user_purchases(call.from_user.id)
    if not purchases:
        return await call.message.answer("У вас пока нет купленных аккаунтов.")
    
    buttons = []
    for idx, p in enumerate(purchases):
        buttons.append([InlineKeyboardButton(text=f"{idx+1}. {p['phone']}", callback_data=f"acc_{p['item_id']}_{p['phone']}")])
    
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await call.message.edit_text("📦 <b>Ваши аккаунты:</b>\nВыберите аккаунт, чтобы получить QR-код для входа.", reply_markup=kb, parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data.startswith("acc_"))
async def account_details(call: types.CallbackQuery):
    parts = call.data.split("_")
    item_id = int(parts[1])
    phone = parts[2]
    
    text = f"✅ <b>Информация об аккаунте</b>\n\n📱 Номер: <code>{phone}</code>"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📩 Получить QR-код", callback_data=f"getcode_{item_id}")]])
    await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await call.answer()

@dp.message(F.text == "🎟 Промокоды")
async def promocodes(m: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚙️ Ввести промокод", callback_data="enter_promo")]])
    await m.answer("Введите промокод, чтобы получить звезды:", reply_markup=kb)

@dp.callback_query(F.data == "enter_promo")
async def enter_promo(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(UserState.waiting_promo_code) 
    await call.message.answer("Отправьте промокод в чат:")
    await call.answer()

@dp.message(UserState.waiting_promo_code)
async def process_promo(m: types.Message, state: FSMContext):
    amount = use_promo(m.text)
    await state.clear()
    if amount:
        update_balance(m.from_user.id, amount)
        await m.answer(f"✅ Промокод активирован! Вы получили {amount} ⭐", reply_markup=get_main_kb(m.from_user.id))
    else:
        await m.answer("❌ Неверный или уже использованный промокод.", reply_markup=get_main_kb(m.from_user.id))

@dp.message(F.text == "👑 Админка")
async def admin_panel(m: types.Message):
    if m.from_user.id != ADMIN_ID: return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Посмотреть баланс Lolz", callback_data="admin_check_lolz")],
        [InlineKeyboardButton(text="📦 Все аккаунты (Покупки)", callback_data="admin_all_purchases")],
        [InlineKeyboardButton(text="👥 Список пользователей", callback_data="admin_users")],
        [InlineKeyboardButton(text="🔍 Проверить ID аккаунта", callback_data="admin_test_id")],
        [InlineKeyboardButton(text="📱 Проверить по номеру", callback_data="admin_test_phone")],
        [InlineKeyboardButton(text="📢 Сделать рассылку", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🎟 Создать промокод", callback_data="admin_create_promo")]
    ])
    await m.answer("👑 <b>Панель владельца</b>", reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "admin_check_lolz")
async def admin_check_lolz(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    await call.answer("Запрашиваю...")
    balance = await get_lolz_balance()
    await call.message.answer(f"💳 <b>Текущий баланс Lolzteam:</b> {balance}₽", parse_mode="HTML")

@dp.callback_query(F.data == "admin_all_purchases")
async def admin_all_purchases(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    purchases = get_all_purchases()
    if not purchases:
        return await call.answer("Покупок еще нет.", show_alert=True)
    
    total_count = len(purchases)
    text = f"📦 <b>Всего куплено аккаунтов:</b> {total_count}\n\n"
    
    for p in purchases[-20:]:
        buyer = f"@{p['buyer']}" if not p['buyer'].isdigit() else f"ID: {p['buyer']}"
        text += f"👤 {buyer} купил за {p['price']} ⭐ ({p['date']})\n"
        
    if total_count > 20:
        text += "...и другие."
        
    await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "admin_users")
async def admin_users(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    users_data = get_all_users_with_names()
    
    text = f"👥 <b>Всего пользователей:</b> {len(users_data)}\n\n"
    for u in users_data[:30]:
        if u["username"]:
            text += f"@{u['username']}\n"
        else:
            text += f"ID: <code>{u['id']}</code>\n"
            
    if len(users_data) > 30: text += "...и другие."
    await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "admin_test_id")
async def admin_test_id(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(UserState.admin_test_id)
    await call.message.answer("Введите ID аккаунта из Lolzteam (например, 276365581):")
    await call.answer()

@dp.message(UserState.admin_test_id)
async def process_admin_test_id(m: types.Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    if not m.text.isdigit():
        return await m.answer("Введите числовой ID.")
    item_id = int(m.text)
    await state.clear()
    await m.answer(f"⏳ Пробую запросить код для ID {item_id}...")
    code = await get_telegram_code(item_id)
    await m.answer(f"Результат для ID {item_id}:\n<code>{code}</code>", parse_mode="HTML")

@dp.callback_query(F.data == "admin_test_phone")
async def admin_test_phone(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(UserState.admin_test_phone)
    await call.message.answer("Введите номер телефона аккаунта (например, 79991234567):")
    await call.answer()

@dp.message(UserState.admin_test_phone)
async def process_admin_test_phone(m: types.Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    phone = m.text
    await state.clear()
    await m.answer(f"⏳ Пробую запросить код для номера {phone}...")
    code = await get_telegram_code_by_phone(phone)
    await m.answer(f"Результат для {phone}:\n<code>{code}</code>", parse_mode="HTML")

@dp.callback_query(F.data == "admin_create_promo")
async def admin_promo_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(UserState.admin_promo_code)
    await call.message.answer("Введите текст промокода (например, KALASHOP):")
    await call.answer()

@dp.message(UserState.admin_promo_code)
async def admin_promo_code(m: types.Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    await state.update_data(promo_code=m.text.upper())
    await state.set_state(UserState.admin_promo_amount)
    await m.answer("Введите количество звезд за активацию промокода:")

@dp.message(UserState.admin_promo_amount)
async def admin_promo_amount(m: types.Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    try:
        amount = int(m.text)
        await state.update_data(promo_amount=amount)
        await state.set_state(UserState.admin_promo_uses)
        await m.answer("Введите количество активаций (например, 1000):")
    except:
        await m.answer("Введите число.")

@dp.message(UserState.admin_promo_uses)
async def admin_promo_uses(m: types.Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    try:
        uses = int(m.text)
        data = await state.get_data()
        code = data.get("promo_code")
        amount = data.get("promo_amount")
        
        create_promo(code, amount, uses)
        await state.clear()
        await m.answer(f"✅ Промокод создан!\n\nКод: <code>{code}</code>\nЗвезд: {amount}\nАктиваций: {uses}", parse_mode="HTML", reply_markup=get_main_kb(m.from_user.id))
    except:
        await m.answer("Введите число.")

@dp.callback_query(F.data == "admin_broadcast")
async def start_broadcast(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(UserState.admin_broadcast)
    await call.message.answer("Отправьте сообщение для рассылки всем пользователям:")
    await call.answer()

@dp.message(UserState.admin_broadcast)
async def process_broadcast(m: types.Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    await state.clear()
    users = get_all_users()
    await m.answer(f"⏳ Начинаю рассылку для {len(users)} пользователей...")
    success = 0
    for uid in users:
        try:
            await m.copy_to(chat_id=int(uid))
            success += 1
            await asyncio.sleep(0.05)
        except: pass
    await m.answer(f"✅ Рассылка завершена!\nДоставлено: {success} из {len(users)}", reply_markup=get_main_kb(m.from_user.id))

@dp.message(F.text == "📜 Правила")
async def rules(m: types.Message):
    text = (
        "⚠️ <b>ПРАВИЛА МАГАЗИНА KALASHOP</b>\n\n"
        "1️⃣ <b>Общие положения</b>\n"
        "• Оплата происходит исключительно в Telegram Stars (⭐).\n"
        "• Совершая покупку, вы автоматически соглашаетесь с данными правилами.\n\n"
        "2️⃣ <b>Гарантия и возврат</b>\n"
        "• На все аккаунты действует гарантия <b>24 часа</b> с момента покупки.\n"
        "• <b>Аккаунты дешевле 100 звезд:</b> Возврат средств за них <b>НЕ ПРОИЗВОДИТСЯ</b>, если аккаунт оказался нерабочим.\n"
        "• <b>Исключение:</b> Возврат возможен <u>ТОЛЬКО</u> при наличии непрерывного <b>видео-доказательства</b> процесса покупки и первой попытки входа.\n"
        "• <b>Аккаунты дороже 100 звезд:</b> Возврат или замена возможны при предоставлении видео-доказательства неработоспособности.\n\n"
        "3️⃣ <b>Безопасность и использование</b>\n"
        "• Сразу после покупки обязательно используйте <b>качественный прокси</b> страны аккаунта.\n"
        "• Не используйте публичные и бесплатные прокси — это моментально приводит к бану аккаунта.\n"
        "• В первые 3 дня не пишите в чаты и не меняйте имя профиля.\n"
        "• Через 24 часа обязательно привяжите Passkey.\n\n"
        "4️⃣ <b>Ответственность</b>\n"
        "• После успешного входа в аккаунт вся ответственность за его сохранность переходит к покупателю.\n\n"
        "5️⃣ <b>Поддержка</b>\n"
        "• По всем вопросам пишите: @aoswat\n\n"
        "❌ <i>Администрация вправе отказать в возврате средств, если не были соблюдены правила безопасности.</i>"
    )
    await m.answer(text, parse_mode="HTML")

@dp.message(F.text == "🆘 Поддержка")
async def support(m: types.Message): 
    await m.answer("Поддержка: @aoswat")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    uvicorn.run(app, host="0.0.0.0", port=port)
