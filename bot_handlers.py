import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import ContextTypes
from db import run_q

WEB_APP_URL = "https://" + "lelachoicebot-2026" + ".onrender.com"
ADMIN_ID = int(os.getenv("ADMIN_ID", "6679706135"))
TELEBIRR = os.getenv("TELEBIRR_NUMBER", "0933219291")
CBE = os.getenv("CBE_ACCOUNT", "1000445170268")
SUPPORT_USER = os.getenv("SUPPORT_USERNAME", "its_mudad")
MIN_WITHDRAW = 50.0
WELCOME_BONUS = 10.0

def main_menu_kb():
    return ReplyKeyboardMarkup([
        ["🎮 Play Bingo", "💰 My Balance"],
        ["➕ Deposit", "💸 Withdraw", "👥 Invite"],
        ["📜 Rules", "🆘 Help / Support"]
    ], resize_keyboard=True)

def get_user(uid):
    return run_q("SELECT user_id, first_name, phone, balance, win_balance, invited_by, referrals FROM users WHERE user_id=?", (uid,), fetch=True)

def is_bonus_claimed(uid, phone=None):
    if phone:
        return bool(run_q("SELECT 1 FROM bonus_claims WHERE user_id=? OR phone=?", (uid, phone), fetch=True))
    return bool(run_q("SELECT 1 FROM bonus_claims WHERE user_id=?", (uid,), fetch=True))

def mark_bonus_claimed(uid, phone):
    if not is_bonus_claimed(uid, phone):
        run_q("INSERT INTO bonus_claims (user_id, phone) VALUES (?, ?)", (uid, phone))

def add_main_balance(uid, d):
    run_q("UPDATE users SET balance=balance+? WHERE user_id=?", (d, uid))

def add_win_balance(uid, d):
    run_q("UPDATE users SET win_balance=win_balance+? WHERE user_id=?", (d, uid))

def deduct_play_balance(uid, amt):
    u = get_user(uid)
    mb, wb = u[3], u[4]
    if mb >= amt: mb -= amt
    else: wb = max(0.0, wb - (amt - mb)); mb = 0.0
    run_q("UPDATE users SET balance=?, win_balance=? WHERE user_id=?", (round(mb, 2), round(wb, 2), uid))
    return round(mb + wb, 2)

def refund_play_balance(uid, amt):
    add_main_balance(uid, amt)
    u = get_user(uid)
    return round(u[3] + u[4], 2)

async def send_play_cards(update: Update, u, db):
    kb = [
        [InlineKeyboardButton("🎮 10 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=10")), InlineKeyboardButton("🎮 20 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=20")), InlineKeyboardButton("🎮 30 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=30"))],
        [InlineKeyboardButton("🔥 50 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=50")), InlineKeyboardButton("💎 100 ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet=100"))]
    ]
    await update.message.reply_text(
        f"👋 እንኳን ወደ LELA BINGO መጡ {u.first_name}!\n💳 Main Balance: {db[3]:.2f} ETB\n🏆 Withdrawable: {db[4]:.2f} ETB\n🎯 መጫወት የሚፈልጉትን መደብ ይምረጡ፦",
        reply_markup=InlineKeyboardMarkup(kb)
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    u = update.effective_user
    db = get_user(u.id)
    if not db:
        inv = int(context.args[0]) if (context.args and context.args[0].isdigit()) else None
        run_q("INSERT INTO users VALUES (?, ?, NULL, 0.0, 0.0, ?, 0)", (u.id, u.first_name, inv))
        db = get_user(u.id)
    if not db[2]:
        btn = KeyboardButton("📱 Share Contact / ስልክ ቁጥር ላክ", request_contact=True)
        await update.message.reply_text("🎁 10 ETB Bonus ለማግኘት ስልክ ቁጥርዎን አንድ ጊዜ ያረጋግጡ፦", reply_markup=ReplyKeyboardMarkup([[btn]], resize_keyboard=True, one_time_keyboard=True))
        return
    await update.message.reply_text("✅ እንኳን ደህና መጡ! ከታች ባለው ሜኑ ይጠቀሙ፦", reply_markup=main_menu_kb())
    await send_play_cards(update, u, db)
    async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if update.message.contact.user_id != u.id: return
    db = get_user(u.id)
    if not db: return
    phone = update.message.contact.phone_number
    if db[2] or is_bonus_claimed(u.id, phone):
        run_q("UPDATE users SET phone=? WHERE user_id=?", (phone, u.id))
        await update.message.reply_text("ℹ️ እንኳን ደህና መጡ! (የ10 ETB ቦነስ በአንድ ስልክ/አካውንት የሚሰጠው አንድ ጊዜ ብቻ ነው)።", reply_markup=main_menu_kb())
    else:
        mark_bonus_claimed(u.id, phone)
        run_q("UPDATE users SET phone=?, balance=balance+? WHERE user_id=?", (phone, WELCOME_BONUS, u.id))
        if db[5]: run_q("UPDATE users SET balance=balance+?, referrals=referrals+1 WHERE user_id=?", (WELCOME_BONUS, db[5]))
        await update.message.reply_text("🎉 እንኳን ደስ ያለዎት! 10.00 ETB ቦነስ ወደ Main Balance ገብቷል!", reply_markup=main_menu_kb())
    await send_play_cards(update, u, get_user(u.id))

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    uid, d = q.from_user.id, q.data
    db = get_user(uid)
    if not db: return await q.message.reply_text("መጀመሪያ /start ይጫኑ።")
    if d.startswith("dep_m_"):
        m = d.split("_")[2]; context.user_data["dep_m"] = m; context.user_data["st"] = "DEP_AMT"
        kb = [[InlineKeyboardButton("10", callback_data="dep_a_10"), InlineKeyboardButton("20", callback_data="dep_a_20"), InlineKeyboardButton("50", callback_data="dep_a_50"), InlineKeyboardButton("100", callback_data="dep_a_100")], [InlineKeyboardButton("200", callback_data="dep_a_200"), InlineKeyboardButton("300", callback_data="dep_a_300"), InlineKeyboardButton("500", callback_data="dep_a_500")]]
        await q.message.reply_text(f"2️⃣ በ {m} የሚያስገቡትን መጠን ይምረጡ (ወይም በቁጥር ይጻፉ)፦", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("dep_a_"):
        amt = float(d.split("_")[2]); m = context.user_data.get("dep_m", "Telebirr")
        context.user_data["dep_a"] = amt; context.user_data["st"] = "DEP_PROOF"
        acc = f"📱 Telebirr: {TELEBIRR} (Murad)" if m == "Telebirr" else f"🏦 CBE: {CBE} (Murad Abaynew)"
        await q.message.reply_text(f"3️⃣ {amt:.2f} ETB ወደሚከተለው አካውንት ልከው ደረሰኙን (Screenshot/SMS) እዚህ ይላኩ፦\n\n{acc}")
    elif d.startswith("adm_dep_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_"); add_main_balance(int(tid), float(amt))
        msg = f"✅ Approved! +{amt} ETB ለ {tid} ተጨምሯል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
        await context.bot.send_message(chat_id=int(tid), text=f"✅ ያስገቡት {amt} ETB ወደ Main Balance ገብቷል!")
    elif d.startswith("adm_rej_") and uid == ADMIN_ID:
        msg = "❌ Rejected!"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
    elif d.startswith("adm_wit_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_"); add_win_balance(int(tid), -float(amt))
        await q.edit_message_text(text=f"✅ Paid! {amt} ETB ከ {tid} ተቀንሷል።")
        await context.bot.send_message(chat_id=int(tid), text=f"✅ የጠየቁት {amt} ETB ተልኳል!")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    txt = (update.message.text or "").strip()
    db = get_user(u.id)
    if not db or not db[2]: return await start(update, context)

    if txt == "🎮 Play Bingo":
        context.user_data["st"] = None
        return await send_play_cards(update, u, db)
    elif txt == "💰 My Balance":
        context.user_data["st"] = None
        return await update.message.reply_text(f"💳 Main Balance (መጫወቻ): {db[3]:.2f} ETB\n🏆 Withdrawable (ወጪ የሚሆን): {db[4]:.2f} ETB\n👥 የተጋበዙ: {db[6]}", reply_markup=main_menu_kb())
    elif txt == "➕ Deposit":
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton("📱 Telebirr", callback_data="dep_m_Telebirr"), InlineKeyboardButton("🏦 CBE", callback_data="dep_m_CBE")]]
        return await update.message.reply_text("1️⃣ ገንዘብ የሚልኩበትን አካውንት ይምረጡ፦", reply_markup=InlineKeyboardMarkup(kb))
    elif txt == "💸 Withdraw":
        if db[4] < MIN_WITHDRAW:
            return await update.message.reply_text(f"❌ ቢያንስ {MIN_WITHDRAW} ETB ያሸነፉት (Withdrawable) ሊኖርዎት ይገባል።\n🏆 ያሸነፉት: {db[4]:.2f} ETB", reply_markup=main_menu_kb())
        context.user_data["st"] = "WIT"
        return await update.message.reply_text(f"💸 Withdraw (ያሸነፉት: {db[4]:.2f} ETB)\nመጠን፣ ባንክ/ቴሌብር እና አካውንት ቁጥር ይላኩ (ምሳሌ: 100 Telebirr 0911223344)")
    elif txt == "👥 Invite":
        context.user_data["st"] = None
        me = (await context.bot.get_me()).username
        return await update.message.reply_text("🔗 መጋበዣ ሊንክ (10 ETB ቦነስ):\nhttps://" + "t.me/" + f"{me}?start={u.id}", reply_markup=main_menu_kb())
    elif txt == "📜 Rules":
        context.user_data["st"] = None
        rules = (
            "📜 የ LELA BINGO የጨዋታ ህጎች፦\n\n"
            "1️⃣ አንድ ተጫዋች በአንድ ዙር እስከ 4 ካርቴላ መያዝ ይችላል (ካርቴላውን መልሰው በመንካት መሰረዝ ይችላሉ)።\n"
            "2️⃣ አግድም፣ ቁልቁል፣ ሰያፍ ወይም 4ቱ ማዕዘኖች ሲዘጉ ሲስተሙ በራሱ BINGO ብሎ ይሸልማል።\n"
            "3️⃣ ብዙ አሸናፊዎች ከተገኙ ሽልማቱ በእኩል ይከፋፈላል።\n"
            "4️⃣ ለ 1 ቁጥር ብቻ ቀርቶት ለተሸነፈ ካርቴላ 30% ወደ Main Balance ይመለሳል።\n"
            "5️⃣ Deposit የተደረገ ገንዘብ መጫወቻ ብቻ ነው፤ ወጪ የሚሆነው ያሸነፉት ገንዘብ (50 ETB+) ብቻ ነው።"
        )
        return await update.message.reply_text(rules, reply_markup=main_menu_kb())
    elif txt == "🆘 Help / Support":
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton("💬 የደንበኞች አገልግሎት (Support)", url="https://" + f"t.me/{SUPPORT_USER}")]]
        return await update.message.reply_text("🆘 እገዛ ወይም ጥያቄ ካለዎት ከታች ያለውን በተን ነክተው ያናግሩን፦", reply_markup=InlineKeyboardMarkup(kb))

    st = context.user_data.get("st")
    if st == "DEP_AMT":
        if not txt.replace(".", "", 1).isdigit() or float(txt) < 10: return await update.message.reply_text("❌ ቢያንስ 10 ETB በቁጥር ያስገቡ።")
        amt = float(txt); m = context.user_data.get("dep_m", "Telebirr")
        context.user_data["dep_a"] = amt; context.user_data["st"] = "DEP_PROOF"
        acc = f"📱 Telebirr: {TELEBIRR} (Murad)" if m == "Telebirr" else f"🏦 CBE: {CBE} (Murad Abaynew)"
        await update.message.reply_text(f"3️⃣ {amt:.2f} ETB ልከው ደረሰኙን (Screenshot/SMS) እዚህ ይላኩ፦\n\n{acc}")
    elif st == "DEP_PROOF":
        m, amt = context.user_data.get("dep_m", "Telebirr"), context.user_data.get("dep_a", 10)
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton(f"✅ Approve (+{int(amt)})", callback_data=f"adm_dep_{u.id}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{u.id}")]]
        msg_txt = f"📥 Deposit | {u.first_name} ({u.id})\n🏦 {m} | 💵 {amt} ETB"
        if update.message.photo: await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=msg_txt, reply_markup=InlineKeyboardMarkup(kb))
        else: await context.bot.send_message(chat_id=ADMIN_ID, text=f"{msg_txt}\n📄 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ ደረሰኝዎ ለአድሚን ተልኳል።", reply_markup=main_menu_kb())
    elif st == "WIT":
        nums = [float(s) for s in txt.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        if not nums or nums[0] < MIN_WITHDRAW or nums[0] > db[4]: return await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ {MIN_WITHDRAW} እስከ {db[4]:.2f} ETB)።")
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton("✅ Paid", callback_data=f"adm_wit_{u.id}_{nums[0]}"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{u.id}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📤 Withdraw: {nums[0]} ETB\n👤 {u.first_name} ({u.id})\n🏦 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል።", reply_markup=main_menu_kb())
        
