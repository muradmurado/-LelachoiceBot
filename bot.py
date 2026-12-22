import os
import sqlite3
import logging
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    WebAppInfo, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

# ================= 1. ማስተካከያ (SETTINGS) =================
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"http://t.me/LelachoiceBot
WEB_APP_URL = "https://YOUR_USERNAME.github.io/lela-bingo/"
SUPPORT_USERNAME = "YourSupportUsername"  # ያለ @its- mudad ይጻፉ
ADMIN_ID = 6679706135 # የእርስዎ የቴሌግራም ID

TELEBIRR_NUMBER = "0933219291"
TELEBIRR_NAME = "Murad"
CBE_ACCOUNT = "1000445170268"
CBE_NAME = "Murad Abaynew"
# ===========================================================

logging.basicConfig(level=logging.INFO)

# Render Web Service እንዳይዘጋ የሚያደርግ ክፍል
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"LELA BINGO Bot is running!")

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

def init_db():
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT,
            phone TEXT,
            balance REAL DEFAULT 0.0,
            invited_by INTEGER,
            referrals INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

async def show_main_menu(update_or_query, context: ContextTypes.DEFAULT_TYPE, user):
    db_user = get_user(user.id)
    bal = db_user[3] if db_user else 0.0
    game_url_with_bal = f"{WEB_APP_URL}?bal={bal:.2f}"

    welcome_text = (
        f"👋 እንኳን ወደ **LELA BINGO** በደህና መጡ {user.first_name}!\n\n"
        f"💰 ያለዎት ቀሪ ሂሳብ: **{bal:.2f} ETB**\n"
        "🎁 የመጀመሪያ ስጦታ: **10 ETB**\n"
        "👥 ጓደኛ ሲጋብዙ: **10 ETB ቦነስ**\n\n"
        "👇 ለመጀመር ከታች ያሉትን ቁልፎች ይጠቀሙ፦"
    )
    keyboard = [
        [InlineKeyboardButton("🎮 Play Bingo (ተጫወት)", web_app=WebAppInfo(url=game_url_with_bal))],
        [
            InlineKeyboardButton("💰 My Balance", callback_data="balance"),
            InlineKeyboardButton("➕ Deposit / ገቢ", callback_data="deposit")
        ],
        [
            InlineKeyboardButton("💸 Withdraw / ወጪ", callback_data="withdraw"),
            InlineKeyboardButton("👥 Invite Friends", callback_data="invite")
        ],
        [InlineKeyboardButton("📞 Support", url=f"https://t.me{SUPPORT_USERNAME}")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    if hasattr(update_or_query, "message") and update_or_query.message:
        await update_or_query.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode="Markdown")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    existing_user = get_user(user.id)

    if not existing_user:
        invited_by = None
        if context.args and context.args[0].isdigit():
            ref_id = int(context.args[0])
            if ref_id != user.id and get_user(ref_id):
                invited_by = ref_id

        conn = sqlite3.connect("lela_bingo.db")
        c = conn.cursor()
        c.execute(
            "INSERT INTO users (user_id, first_name, balance, invited_by) VALUES (?, ?, ?, ?)",
            (user.id, user.first_name, 0.0, invited_by)
        )
        conn.commit()
        conn.close()
        existing_user = get_user(user.id)

    if not existing_user[2]:
        contact_btn = KeyboardButton("📱 ስልክ ቁጥር ላክ (Share Contact)", request_contact=True)
        markup = ReplyKeyboardMarkup([[contact_btn]], resize_keyboard=True, one_time_keyboard=True)
        await update.message.reply_text(
            f"ሰላም {user.first_name}! 👋\n\n"
            "የ **10 ETB** የእንኳን ደህና መጡ ቦነስ ለመቀበል እና መጫወት ለመጀመር እባክዎ ከታች ያለውን ቁልፍ በመጫን ስልክ ቁጥርዎን ያረጋግጡ።",
            reply_markup=markup
        )
    else:
        await show_main_menu(update, context, user)

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    contact = update.message.contact
    if contact.user_id != user.id:
        await update.message.reply_text("⚠️ እባክዎ የራስዎን ስልክ ቁጥር ብቻ ይላኩ።")
        return

    db_user = get_user(user.id)
    if db_user and not db_user[2]:
        conn = sqlite3.connect("lela_bingo.db")
        c = conn.cursor()
        c.execute("UPDATE users SET phone = ?, balance = balance + 10.0 WHERE user_id = ?", (contact.phone_number, user.id))
        invited_by = db_user[4]
        if invited_by:
            c.execute("UPDATE users SET balance = balance + 10.0, referrals = referrals + 1 WHERE user_id = ?", (invited_by,))
        conn.commit()
        conn.close()

        await update.message.reply_text(
            "✅ ስልክ ቁጥርዎ ተረጋግጧል! **10.00 ETB** ቦነስ አግኝተዋል።",
            reply_markup=ReplyKeyboardRemove(),
            parse_mode="Markdown"
        )
        await show_main_menu(update, context, user)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    db_user = get_user(user.id)

    if query.data == "balance":
        bal = db_user[3] if db_user else 0.0
        refs = db_user[5] if db_user else 0
        await query.message.reply_text(
            f"👤 **ተጫዋች:** {user.first_name}\n"
            f"🆔 **የእርስዎ ID:** `{user.id}`\n"
            f"💰 **ቀሪ ሂሳብ (Balance):** {bal:.2f} ETB\n"
            f"👥 **የጋበዟቸው ሰዎች:** {refs}",
            parse_mode="Markdown"
        )

    elif query.data == "deposit":
        deposit_msg = (
            "💳 **ገንዘብ ገቢ ለማድረግ (Deposit):**\n\n"
            "1️⃣ **በቴሌብር (Telebirr):**\n"
            f"📱 ስልክ: `{TELEBIRR_NUMBER}`\n"
            f"👤 ስም: **{TELEBIRR_NAME}**\n\n"
            "2️⃣ **በኢትዮጵያ ንግድ ባንክ (CBE):**\n"
            f"🏦 አካውንት: `{CBE_ACCOUNT}`\n"
            f"👤 ስም: **{CBE_NAME}**\n\n"
            "📌 **ማሳሰቢያ:**\n"
            f"• ገንዘቡን ካስገቡ በኋላ የደረሰኙን ፎቶ (Screenshot) እና የእርስዎን ID (`{user.id}`) ወደ @{SUPPORT_USERNAME} ይላኩ።\n"
            "• ዝቅተኛ ገቢ: **10 ETB**"
        )
        await query.message.reply_text(deposit_msg, parse_mode="Markdown")

    elif query.data == "withdraw":
        bal = db_user[3] if db_user else 0.0
        await query.message.reply_text(
            "💸 **ገንዘብ ወጪ ለማድረግ (Withdraw):**\n\n"
            f"💰 ያለዎት ቀሪ ሂሳብ: **{bal:.2f} ETB**\n"
            f"🆔 የእርስዎ ID: `{user.id}`\n"
            "ዝቅተኛ ወጪ ማድረጊያ: **50 ETB**\n\n"
            f"ወጪ ለማድረግ ID-ዎን፣ መጠኑን እና የTelebirr/CBE አካውንትዎን ወደ @{SUPPORT_USERNAME} ይላኩ።",
            parse_mode="Markdown"
        )

    elif query.data == "invite":
        bot_username = context.bot.username
        ref_link = f"https://t.me{bot_username}?start={user.id}"
        await query.message.reply_text(
            "👥 **ጓደኞችዎን ይጋብዙና 10 ETB ያግኙ!**\n\n"
            "ጓደኛዎ በዚህ ሊንክ ገብቶ ስልኩን ሲያረጋግጥ ወዲያውኑ **10 ETB** ወደ ሂሳብዎ ይገባል፦\n"
            f"`{ref_link}`",
            parse_mode="Markdown"
        )

async def add_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or len(context.args) != 2:
        return
    try:
        target_id, amount = int(context.args[0]), float(context.args[1])
    except ValueError:
        return
    if not get_user(target_id):
        await update.message.reply_text("❌ ተጫዋቹ አልተገኘም።")
        return
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, target_id))
    conn.commit()
    conn.close()
    await update.message.reply_text(f"✅ ለተጫዋች `{target_id}` **{amount:.2f} ETB** ተጨምሯል!", parse_mode="Markdown")

async def deduct_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or len(context.args) != 2:
        return
    try:
        target_id, amount = int(context.args[0]), float(context.args[1])
    except ValueError:
        return
    db_user = get_user(target_id)
    if not db_user or db_user[3] < amount:
        await update.message.reply_text("⚠️ ተጫዋቹ አልተገኘም ወይም ቀሪ ሂሳቡ አይበቃም።")
        return
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, target_id))
    conn.commit()
    conn.close()
    await update.message.reply_text(f"✅ ከተጫዋች `{target_id}` ሂሳብ ላይ **{amount:.2f} ETB** ተቀንሷል!", parse_mode="Markdown")

def main():
    init_db()
    # Render Port እንዲያገኝ የዌብ ሰርቨሩን በጀርባ ማስነሳት
    threading.Thread(target=run_health_server, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add_balance))
    app.add_handler(CommandHandler("deduct", deduct_balance))
    app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    app.add_handler(CallbackQueryHandler(button_handler))
    print("LELA BINGO Bot ስራ ጀምሯል...")
    app.run_polling()

if __name__ == "__main__":
    main()
    
