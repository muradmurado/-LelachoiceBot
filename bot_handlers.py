import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import ContextTypes

WEB_APP_URL = "https://" + "lelachoicebot-2026" + ".onrender.com"
ADMIN_ID = 6679706135
TELEBIRR_NUMBER = "0933219291"
TELEBIRR_NAME = "Murad"
CBE_ACCOUNT = "1000445170268"
CBE_NAME = "Murad Abaynew"
MIN_WITHDRAW = 50.0

def get_user(uid):
    conn = sqlite3.connect("lela_bingo.db")
    row = conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
    conn.close()
    return row

def update_balance(uid, delta):
    conn = sqlite3.connect("lela_bingo.db")
    conn.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (delta, uid))
    conn.commit()
    conn.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    u = update.effective_user
    db = get_user(u.id)
    if not db:
        inv = int(context.args[0]) if (context.args and context.args[0].isdigit()) else None
        conn = sqlite3.connect("lela_bingo.db")
        conn.execute("INSERT INTO users (user_id, first_name, balance, invited_by) VALUES (?, ?, 0.0, ?)", (u.id, u.first_name, inv))
        conn.commit()
        conn.close()
        db = get_user(u.id)
    if not db[2]:
        btn = KeyboardButton("📱 Share Contact / ስልክ ቁጥር ላክ", request_contact=True)
        await update.message.reply_text("🎁 10 ETB Bonus ለማግኘት ስልክ ቁጥርዎን ያረጋግጡ፦", reply_markup=ReplyKeyboardMarkup([[btn]], resize_keyboard=True, one_time_keyboard=True))
        return
    kb = [
        [InlineKeyboardButton("🎮 10 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=10")), InlineKeyboardButton("🎮 20 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=20")), InlineKeyboardButton("🎮 30 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=30"))],
        [InlineKeyboardButton("🔥 50 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=50")), InlineKeyboardButton("💎 100 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=100"))],
        [InlineKeyboardButton("💰 My Balance", callback_data="bal"), InlineKeyboardButton("➕ Deposit", callback_data="dep")],
        [InlineKeyboardButton("💸 Withdraw", callback_data="wit"), InlineKeyboardButton("👥 Invite", callback_data="inv")]
    ]
    await update.message.reply_text(f"👋 እንኳን ወደ LELA BINGO መጡ {u.first_name}!\n💰 ቀሪ ሂሳብ: {db[3]:.2f} ETB\n🎯 መጫወት የሚፈልጉትን የብር መጠን ይምረጡ፦", reply_markup=InlineKeyboardMarkup(kb))

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if update.message.contact.user_id == u.id:
        db = get_user(u.id)
        if db and not db[2]:
            conn = sqlite3.connect("lela_bingo.db")
            conn.execute("UPDATE users SET phone = ?, balance = balance + 10.0 WHERE user_id = ?", (update.message.contact.phone_number, u.id))
            if db[4]:
                conn.execute("UPDATE users SET balance = balance + 10.0, referrals = referrals + 1 WHERE user_id = ?", (db[4],))
            conn.commit()
            conn.close()
            await update.message.reply_text("✅ 10.00 ETB ቦነስ ተሰጥቶዎታል! /start ይጫኑ።", reply_markup=ReplyKeyboardRemove())

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    db = get_user(uid)
    d = q.data
    if not db:
        await q.message.reply_text("እባክዎ መጀመሪያ /start ይጫኑ።")
        return
    if d == "bal":
        await q.message.reply_text(f"💰 ቀሪ ሂሳብ: {db[3]:.2f} ETB\n👥 የተጋበዙ: {db[5]}")
    elif d == "dep":
        context.user_data["state"] = "WAIT_DEPOSIT"
        await q.message.reply_text(f"➕ Deposit\n📱 Telebirr: {TELEBIRR_NUMBER} ({TELEBIRR_NAME})\n🏦 CBE: {CBE_ACCOUNT} ({CBE_NAME})\n\nከላኩ በኋላ ደረሰኝ (Screenshot/SMS) እዚህ ይላኩ።")
    elif d == "wit":
        if db[3] < MIN_WITHDRAW:
            await q.message.reply_text(f"❌ ዝቅተኛው ማውጫ {MIN_WITHDRAW} ETB ነው። ቀሪ ሂሳብዎ: {db[3]:.2f} ETB")
            return
        context.user_data["state"] = "WAIT_WITHDRAW"
        await q.message.reply_text(f"💸 Withdraw (ያለዎት: {db[3]:.2f} ETB)\nመጠን፣ ባንክ/ቴሌብር እና አካውንት ቁጥር ጽፈው ይላኩ (ምሳሌ: 100 Telebirr 0911223344)")
    elif d == "inv":
        me = (await context.bot.get_me()).username
        link = "https://" + "t.me/" + f"{me}?start={uid}"
        await q.message.reply_text(f"🔗 መጋበዣ ሊንክ (10 ETB ቦነስ):\n{link}")
    elif d.startswith("adm_dep_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_")
        update_balance(int(tid), float(amt))
        msg = f"✅ Approved! +{amt} ETB ለ {tid} ተጨምሯል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
        await context.bot.send_message(chat_id=int(tid), text=f"✅ {amt} ETB ወደ ሂሳብዎ ገብቷል! /start ይጫኑ።")
    elif d.startswith("adm_rej_") and uid == ADMIN_ID:
        tid = int(d.split("_")[2])
        msg = f"❌ Rejected! ለ {tid} ውድቅ ተደርጓል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
    elif d.startswith("adm_wit_ok_") and uid == ADMIN_ID:
        _, _, _, tid, amt = d.split("_")
        update_balance(int(tid), -float(amt))
        await q.edit_message_text(text=f"✅ Withdraw Paid! {amt} ETB ከ {tid} ተቀንሷል።")
        await context.bot.send_message(chat_id=int(tid), text=f"✅ የጠየቁት {amt} ETB ወደ አካውንትዎ ተልኳል!")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    st = context.user_data.get("state")
    if st == "WAIT_DEPOSIT":
        context.user_data["state"] = None
        kb = [
            [InlineKeyboardButton("+10", callback_data=f"adm_dep_{u.id}_10"), InlineKeyboardButton("+20", callback_data=f"adm_dep_{u.id}_20"), InlineKeyboardButton("+30", callback_data=f"adm_dep_{u.id}_30"), InlineKeyboardButton("+50", callback_data=f"adm_dep_{u.id}_50")],
            [InlineKeyboardButton("+100", callback_data=f"adm_dep_{u.id}_100"), InlineKeyboardButton("+200", callback_data=f"adm_dep_{u.id}_200"), InlineKeyboardButton("+300", callback_data=f"adm_dep_{u.id}_300")],
            [InlineKeyboardButton("+500", callback_data=f"adm_dep_{u.id}_500"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{u.id}")]
        ]
        txt = f"📥 Deposit | {u.first_name} ({u.id})"
        if update.message.photo:
            await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=txt, reply_markup=InlineKeyboardMarkup(kb))
        else:
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"{txt}\n{update.message.text}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ ለአድሚን ተልኳል፤ ሲረጋገጥ ሂሳብዎ ይጨመራል።")
    elif st == "WAIT_WITHDRAW":
        txt = update.message.text or ""
        nums = [float(s) for s in txt.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        db = get_user(u.id)
        if not nums or nums[0] < MIN_WITHDRAW or nums[0] > db[3]:
            await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ {MIN_WITHDRAW} እስከ {db[3]:.2f} ETB)።")
            return
        context.user_data["state"] = None
        kb = [[InlineKeyboardButton("✅ Paid", callback_data=f"adm_wit_ok_{u.id}_{nums[0]}"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{u.id}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📤 Withdraw: {nums[0]} ETB\n👤 {u.first_name} ({u.id})\n🏦 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል።")
        
