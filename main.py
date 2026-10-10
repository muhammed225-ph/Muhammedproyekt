import os
import asyncio
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
import yt_dlp
import requests

# ----------------- НАСТРОЙКИ И ТОКЕНЫ -----------------
TELEGRAM_BOT_TOKEN = "8963205281:AAE9HCjcQFU-wHHMfUnSLGkO-bX4NwtxJQ0"  # Токен от @BotFather
CRYPTO_BOT_TOKEN = "646311:AAsdJLek43DHpb4jIVcHJPhZwslWQJWCoPB"
BOT_USERNAME = "Download_video_bot"  # Username вашего бота без @
# ------------------------------------------------------

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()

paid_users = set()
user_invoices = {}

def create_crypto_invoice(user_id: int, amount_usd: float = 1.5):
    url = "https://pay.crypt.bot/api/createInvoice"
    headers = {"Crypto-Pay-API-Token": CRYPTO_BOT_TOKEN}
    
    payload = {
        "asset": "USDT",
        "amount": str(amount_usd),
        "description": f"Безлимит для ID {user_id} на 30 дней",
        "paid_btn_name": "openBot",
        "paid_btn_url": f"https://t.me/{BOT_USERNAME}"
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers)
        res = response.json()
        print("--- Ответ от CryptoBot API ---", res)
        
        if res.get("ok"):
            invoice_id = res["result"]["invoice_id"]
            pay_url = res["result"]["pay_url"]
            user_invoices[user_id] = invoice_id
            return pay_url
    except Exception as e:
        print(f"Ошибка при запросе к API CryptoBot: {e}")
    return None

def check_invoice_status(invoice_id: int):
    url = f"https://pay.crypt.bot/api/getInvoices?invoice_ids={invoice_id}"
    headers = {"Crypto-Pay-API-Token": CRYPTO_BOT_TOKEN}
    try:
        res = requests.post(url, headers=headers).json()
        if res.get("ok") and res["result"]["items"]:
            status = res["result"]["items"][0]["status"]
            return status == "paid"
    except Exception as e:
        print(f"Ошибка проверки счета: {e}")
    return False

@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    await message.answer(
        "👋 **Привет!** Отправь мне ссылку на видео из **TikTok, Instagram Reels или Shorts**, "
        "и я скачаю его без водяных знаков.\n\n"
        "💳 Для покупки безлимита на месяц нажми /buy\n"
        "🔄 Проверить статус оплаты: /check"
    )

@dp.message(Command("buy"))
async def buy_cmd(message: types.Message):
    user_id = message.from_user.id
    if user_id in paid_users:
        await message.answer("🎉 У вас уже активирована подписка!")
        return

    pay_url = create_crypto_invoice(user_id, amount_usd=1.5)
    
    if pay_url:
        builder = types.InlineKeyboardMarkup(inline_keyboard=[
            [types.InlineKeyboardButton(text="💳 Оплатить $1.50 в USDT", url=pay_url)],
            [types.InlineKeyboardButton(text="✅ Проверить оплату", callback_data="check_pay")]
        ])
        await message.answer(
            "Перейди по ссылке ниже для оплаты подписки.\n"
            "После оплаты нажми **«Проверить оплату»** или отправь команду /check!", 
            reply_markup=builder
        )
    else:
        await message.answer("❌ Не удалось создать счет. Попробуйте позже.")

@dp.callback_query(F.data == "check_pay")
@dp.message(Command("check"))
async def check_payment(event: types.Message | types.CallbackQuery):
    user_id = event.from_user.id if isinstance(event, types.Message) else event.from_user.id
    message = event if isinstance(event, types.Message) else event.message

    if user_id in paid_users:
        await message.answer("🎉 У вас уже активирована подписка!")
        return

    invoice_id = user_invoices.get(user_id)
    if not invoice_id:
        await message.answer("❌ Вы еще не создавали счет. Нажмите /buy чтобы купить подписку.")
        return

    if check_invoice_status(invoice_id):
        paid_users.add(user_id)
        await message.answer("🎉 **Оплата подтверждена!** Премиум-доступ активирован.")
    else:
        await message.answer("⏳ Оплата еще не поступила. Оплатите счет в CryptoBot и попробуйте снова.")

@dp.message(F.text.startswith("http"))
async def download_video(message: types.Message):
    url = message.text.strip()
    status_msg = await message.answer("⏳ Скачиваю видео...")
    
    filename = f"video_{message.from_user.id}.mp4"
    
    ydl_opts = {
        'format': 'best',
        'outtmpl': filename,
        'quiet': True,
        'no_warnings': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        if os.path.exists(filename):
            video_file = types.FSInputFile(filename)
            await message.answer_video(video=video_file, caption="✅ Вот твое видео!")
            os.remove(filename)
            await status_msg.delete()
        else:
            await status_msg.edit_text("❌ Не удалось обработать ссылку.")
            
    except Exception as e:
        await status_msg.edit_text("❌ Ошибка при скачивании. Проверь правильность ссылки.")
        if os.path.exists(filename):
            os.remove(filename)

async def main():
    print("🚀 Бот запущен и готов к работе...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
