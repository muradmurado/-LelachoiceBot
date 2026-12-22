import os
import sqlite3
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    WebAppInfo, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import ContextTypes

WEB_APP_URL = "https://onrender.com"
ADMIN_ID = int(os.getenv("ADMIN_ID", "6679706135"))

TELEBIRR_NUMBER = os.getenv("TELEBIRR_NUMBER", "09XXXXXXXX")
TELEBIRR_NAME = os.getenv("TELEBIRR_NAME", "Admin")
CBE_ACCOUNT = os.getenv("CBE_ACCOUNT", "1000XXXXXXXXX")
CBE_NAME = os.getenv("CBE_NAME", "Admin Name")
MIN_WITHDRAW = 50.0

def get_user(user_id):
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

def update_balance(user_id, delta):
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (delta, user_id))
    conn.commit()
    conn.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    user = update.effective_user
    db_user = get_user(user.id)
    if not db_user:
        inv = int(context.args[0]) if (context.args and context.args[0].isdigit()) else None
        conn = sqlite3.connect("lela_bingo.db")
        c = conn.cursor()
        c.execute("INSERT INTO users (user_id, first_name, balance, invited_by) VALUES (?, ?, 0.0, ?)", (user.id, user.first_name, inv))
        conn.commit()
        conn.close()
        db_user = get_user(user.id)

    if not db_user[2]:
        btn = KeyboardButton("📱 Share Contact / ስልክ ቁጥር ላክ", request_contact=True)
        await update.message.reply_text(
            "🎁 **10 ETB Bonus** ለማግኘት ስልክ ቁጥርዎን ያረጋግጡ፦",
            reply_markup=ReplyKeyboardMarkup([[btn]], resize_keyboard=True, one_time_keyboard=True),
            parse_mode="Markdown"
        )
        return

    kb = [
        [
            InlineKeyboardButton("🎮 10 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={user.id}&bet=10")),
            InlineKeyboardButton("🎮 20 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={user.id}&bet=20")),
            InlineKeyboardButton("🎮 30 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={user.id}&bet=30"))
        ],
        [
            InlineKeyboardButton("🔥 50 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={user.id}&bet=50")),
            InlineKeyboardButton("💎 100 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={user.id}&bet=100"))
        ],
        [InlineKeyboardButton("💰 My Balance", callback_data="bal"), InlineKeyboardButton("➕ Deposit", callback_data="dep")],
        [InlineKeyboardButton("💸 Withdraw", callback_data="wit"), InlineKeyboardButton("👥 Invite", callback_data="inv")]
    ]
    await update.message.reply_text(
        f"👋 እንኳን ወደ **LELA BINGO** መጡ {user.first_name}!\n"
        f"💰 ቀሪ ሂሳብ: **{db_user[3]:.2f} ETB**\n"
        f"🎯 መጫወት የሚፈልጉትን የብር መጠን (10 - 100 ETB) ከታች ይምረጡ፦",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
  async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if update.message.contact.user_id == user.id:
        db_user = get_user(user.id)
        if db_user and not db_user[2]:
            conn = sqlite3.connect("lela_bingo.db")
            c = conn.cursor()
            c.execute("UPDATE users SET phone = ?, balance = balance + 10.0 WHERE user_id = ?", (update.message.contact.phone_number, user.id))
            if db_user[4]:
                c.execute("UPDATE users SET balance = balance + 10.0, referrals = referrals + 1 WHERE user_id = ?", (db_user[4],))
            conn.commit()
            conn.close()
            await update.message.reply_text("✅ **10.00 ETB** ቦነስ ተሰጥቶዎታል! /start ይጫኑ።", reply_markup=ReplyKeyboardRemove(), parse_mode="Markdown")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    db_user = get_user(user_id)
    data = query.data

    if not db_user:
        await query.message.reply_text("እባክዎ መጀመሪያ /start ይጫኑ።")
        return

    if data == "bal":
        await query.message.reply_text(f"💰 ቀሪ ሂሳብ: **{db_user[3]:.2f} ETB**\n👥 የተጋበዙ: **{db_user[5]}**", parse_mode="Markdown")

    elif data == "dep":
        context.user_data["state"] = "WAIT_DEPOSIT"
        await query.message.reply_text(
            f"➕ **Deposit**\n📱 **Telebirr:** `{TELEBIRR_NUMBER}` ({TELEBIRR_NAME})\n🏦 **CBE:** `{CBE_ACCOUNT}` ({CBE_NAME})\n\nከላኩ በኋላ **ደረሰኝ (Screenshot/SMS)** እዚህ ይላኩ።",
            parse_mode="Markdown"
        )

    elif data == "wit":
        if db_user[3] < MIN_WITHDRAW:
            await query.message.reply_text(f"❌ ዝቅተኛው ማውጫ **{MIN_WITHDRAW} ETB** ነው። ቀሪ ሂሳብዎ: **{db_user[3]:.2f} ETB**", parse_mode="Markdown")
            return
        context.user_data["state"] = "WAIT_WITHDRAW"
        await query.message.reply_text(f"💸 **Withdraw** (ያለዎት: **{db_user[3]:.2f} ETB**)\nመጠን፣ ባንክ/ቴሌብር እና አካውንት ቁጥር ጽፈው ይላኩ (ምሳሌ: `100 Telebirr 0911223344`)", parse_mode="Markdown")

    elif data == "inv":
        bot_username = (await context.bot.get_me()).username
        await query.message.reply_text(f"🔗 መጋበዣ ሊንክ (10 ETB ቦነስ):\n`https://t.me{bot_username}?start={user_id}`", parse_mode="Markdown")

    elif data.startswith("adm_dep_") and user_id == ADMIN_ID:
        _, _, tid, amt = data.split("_")
        update_balance(int(tid), float(amt))
        msg = f"✅ Approved! +{amt} ETB ለ {tid} ተጨምሯል።"
        await (query.edit_message_caption(caption=msg) if query.message.caption else query.edit_message_text(text=msg))
        try:
            await context.bot.send_message(chat_id=int(tid), text=f"✅ **{amt} ETB** ወደ ሂሳብዎ ገብቷል! /start ይጫኑ።", parse_mode="Markdown")
        except Exception:
            pass

    elif data.startswith("adm_rej_") and user_id == ADMIN_ID:
        tid = int(data.split("_")[2])
        msg = f"❌ Rejected! ለ {tid} ውድቅ ተደርጓል።"
        await (query.edit_message_caption(caption=msg) if query.message.caption else query.edit_message_text(text=msg))

    elif data.startswith("adm_wit_ok_") and user_id == ADMIN_ID:
        _, _, _, tid, amt = data.split("_")
        update_balance(int(tid), -float(amt))
        await query.edit_message_text(text=f"✅ Withdraw Paid! {amt} ETB ከ {tid} ተቀንሷል።")
        try:
            await context.bot.send_message(chat_id=int(tid), text=f"✅ የጠየቁት **{amt} ETB** ወደ አካውንትዎ ተልኳል!", parse_mode="Markdown")
        except Exception:
            pass

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    state = context.user_data.get("state")

    if state == "WAIT_DEPOSIT":
        context.user_data["state"] = None
        kb = [
            [InlineKeyboardButton("+10", callback_data=f"adm_dep_{user.id}_10"), InlineKeyboardButton("+20", callback_data=f"adm_dep_{user.id}_20"), InlineKeyboardButton("+30", callback_data=f"adm_dep_{user.id}_30")],
            [InlineKeyboardButton("+50", callback_data=f"adm_dep_{user.id}_50"), InlineKeyboardButton("+100", callback_data=f"adm_dep_{user.id}_100"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{user.id}")]
        ]
        txt = f"📥 **Deposit** | {user.first_name} (`{user.id}`)"
        if update.message.photo:
            await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
        else:
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"{txt}\n{update.message.text}", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
        await update.message.reply_text("⏳ ለአድሚን ተልኳል፤ ሲረጋገጥ ሂሳብዎ ይጨመራል።")

    elif state == "WAIT_WITHDRAW":
        text = update.message.text or ""
        nums = [float(s) for s in text.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        db_user = get_user(user.id)
        if not nums or nums[0] < MIN_WITHDRAW or nums[0] > db_user[3]:
            await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ {MIN_WITHDRAW} እስከ {db_user[3]:.2f} ETB)።")
            return
        context.user_data["state"] = None
        kb = [[InlineKeyboardButton("✅ Paid", callback_data=f"adm_wit_ok_{user.id}_{nums[0]}"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{user.id}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📤 **Withdraw**: {nums[0]} ETB\n👤 {user.first_name} (`{user.id}`)\n🏦 {text}", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል።")
        
