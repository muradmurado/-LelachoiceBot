import os
from datetime import datetime, timezone, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import ContextTypes
from db import run_q

WEB_APP_URL = "https://" + "lelachoicebot-2026" + ".onrender.com"
ADMIN_ID = int(os.getenv("ADMIN_ID", "6679706135"))
TELEBIRR = os.getenv("TELEBIRR_NUMBER", "0933219291")
CBE = os.getenv("CBE_ACCOUNT", "1000445170268")
SUPPORT_USER = os.getenv("SUPPORT_USERNAME", "its_mudad")

def get_bonus_rate():
    now = datetime.now(timezone(timedelta(hours=3)))
    if 16 <= now.hour < 20:
        if now.weekday() == 4: return 0.50, "🎉 የጁምዓ ልዩ +50% ቦነስ"
        if now.weekday() == 6: return 1.00, "🔥 የእሁድ ልዩ +100% ቦነስ"
    return 0.0, ""

def menu_kb():
    return ReplyKeyboardMarkup([["🎮 Play Bingo", "💰 My Balance"], ["➕ Deposit", "💸 Withdraw", "👥 Invite"], ["📜 Rules", "🆘 Help / Support"]], resize_keyboard=True)

def get_user(uid):
    return run_q("SELECT user_id, first_name, phone, balance, win_balance, invited_by, referrals, weekly_games FROM users WHERE user_id=?", (uid,), fetch=True)

def add_main_balance(uid, d): run_q("UPDATE users SET balance=balance+? WHERE user_id=?", (d, uid))
def add_win_balance(uid, d): run_q("UPDATE users SET win_balance=win_balance+? WHERE user_id=?", (d, uid))
def add_weekly_game(uid): run_q("UPDATE users SET weekly_games=COALESCE(weekly_games,0)+1 WHERE user_id=?", (uid,))

def deduct_play_balance(uid, amt):
    u = get_user(uid); mb, wb = u[3], u[4]
    if mb >= amt: mb -= amt
    else: wb = max(0.0, wb - (amt - mb)); mb = 0.0
    run_q("UPDATE users SET balance=?, win_balance=? WHERE user_id=?", (round(mb, 2), round(wb, 2), uid))
    return round(mb + wb, 2)

def refund_play_balance(uid, amt):
    add_main_balance(uid, amt); u = get_user(uid)
    return round(u[3] + u[4], 2)

async def send_cards(update: Update, u, db):
    kb = [[InlineKeyboardButton(f"🎮 {b} ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet={b}")) for b in [10, 20, 30]], [InlineKeyboardButton(f"🔥 {b} ETB", web_app=WebAppInfo(url=f"{WEB_APP_URL}?uid={u.id}&bet={b}")) for b in [50, 100]]]
    await update.message.reply_text(f"👋 እንኳን ወደ LELA BINGO መጡ {u.first_name}!\n💳 Main Balance: {db[3]:.2f} ETB\n🏆 Withdrawable: {db[4]:.2f} ETB\n🎁 ጁምዓ 10:00–2:00 (+50% ቦነስ) | እሁድ 10:00–2:00 (+100% ቦነስ)\n🎯 መጫወት የሚፈልጉትን መደብ ይምረጡ፦", reply_markup=InlineKeyboardMarkup(kb))
  async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear(); u = update.effective_user; db = get_user(u.id)
    if not db:
        inv = int(context.args[0]) if (context.args and context.args[0].isdigit()) else None
        run_q("INSERT INTO users VALUES (?, ?, NULL, 0.0, 0.0, ?, 0, 0)", (u.id, u.first_name, inv))
        db = get_user(u.id)
    if not db[2]:
        btn = KeyboardButton("📱 Share Contact / ስልክ ቁጥር ላክ", request_contact=True)
        return await update.message.reply_text("🎁 10 ETB Bonus ለማግኘት ስልክ ቁጥርዎን አንድ ጊዜ ያረጋግጡ፦", reply_markup=ReplyKeyboardMarkup([[btn]], resize_keyboard=True, one_time_keyboard=True))
    await update.message.reply_text("✅ እንኳን ደህና መጡ! ከታች ባለው ሜኑ ይጠቀሙ፦", reply_markup=menu_kb())
    await send_cards(update, u, db)

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if update.message.contact.user_id != u.id: return
    db = get_user(u.id)
    if not db: return
    ph = update.message.contact.phone_number
    claimed = bool(run_q("SELECT 1 FROM bonus_claims WHERE user_id=? OR phone=?", (u.id, ph), fetch=True))
    if db[2] or claimed:
        run_q("UPDATE users SET phone=? WHERE user_id=?", (ph, u.id))
        await update.message.reply_text("ℹ️ እንኳን ደህና መጡ! (የ10 ETB ቦነስ የሚሰጠው አንድ ጊዜ ብቻ ነው)።", reply_markup=menu_kb())
    else:
        run_q("INSERT INTO bonus_claims (user_id, phone) VALUES (?, ?)", (u.id, ph))
        run_q("UPDATE users SET phone=?, balance=balance+10.0 WHERE user_id=?", (ph, u.id))
        if db[5]: run_q("UPDATE users SET balance=balance+10.0, referrals=referrals+1 WHERE user_id=?", (db[5],))
        await update.message.reply_text("🎉 እንኳን ደስ ያለዎት! 10.00 ETB ቦነስ ወደ Main Balance ገብቷል!", reply_markup=menu_kb())
    await send_cards(update, u, get_user(u.id))

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer(); uid, d = q.from_user.id, q.data
    if d.startswith("dep_m_"):
        m = d.split("_")[2]; context.user_data["dep_m"] = m; context.user_data["st"] = "DEP_AMT"
        kb = [[InlineKeyboardButton(str(a), callback_data=f"dep_a_{a}") for a in [10, 20, 50, 100]], [InlineKeyboardButton(str(a), callback_data=f"dep_a_{a}") for a in [200, 300, 500]]]
        await q.message.reply_text(f"2️⃣ በ {m} የሚያስገቡትን መጠን ይምረጡ (ወይም በቁጥር ይጻፉ)፦", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("dep_a_"):
        amt = float(d.split("_")[2]); m = context.user_data.get("dep_m", "Telebirr"); rate, btxt = get_bonus_rate()
        context.user_data["dep_a"] = amt; context.user_data["st"] = "DEP_PROOF"
        acc = f"📱 Telebirr: {TELEBIRR} (Murad)" if m == "Telebirr" else f"🏦 CBE: {CBE} (Murad Abaynew)"
        extra = f"\n{btxt}: +{amt*rate:.2f} ETB ተጨማሪ ቦነስ ያገኛሉ!" if rate > 0 else ""
        await q.message.reply_text(f"3️⃣ {amt:.2f} ETB ወደሚከተለው አካውንት ልከው ደረሰኙን (Screenshot/SMS) እዚህ ይላኩ፦{extra}\n\n{acc}")
    elif d.startswith("adm_dep_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_"); add_main_balance(int(tid), float(amt))
        run_q("UPDATE tx_history SET status='APPROVED' WHERE user_id=? AND tx_type='DEPOSIT' AND status='PENDING'", (int(tid),))
        msg = f"✅ Approved! +{amt} ETB ለ {tid} ተጨምሯል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
        await context.bot.send_message(chat_id=int(tid), text=f"✅ ያስገቡት ገንዘብ (ከቦነስ ጋር ጠቅላላ +{amt} ETB) ወደ Main Balance ገብቷል!")
    elif d.startswith("adm_rej_") and uid == ADMIN_ID:
        tid = int(d.split("_")[2]); run_q("UPDATE tx_history SET status='REJECTED' WHERE user_id=? AND status='PENDING'", (tid,))
        await (q.edit_message_caption(caption="❌ Rejected!") if q.message.caption else q.edit_message_text(text="❌ Rejected!"))
    elif d.startswith("adm_wit_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_"); add_win_balance(int(tid), -float(amt))
        run_q("UPDATE tx_history SET status='PAID' WHERE user_id=? AND tx_type='WITHDRAW' AND status='PENDING'", (int(tid),))
        await q.edit_message_text(text=f"✅ Paid! {amt} ETB ከ {tid} ተቀንሷል።")
        await context.bot.send_message(chat_id=int(tid), text=f"✅ የጠየቁት {amt} ETB ተልኳል!")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u, txt = update.effective_user, (update.message.text or "").strip(); db = get_user(u.id)
    if not db or not db[2]: return await start(update, context)
    if txt == "🎮 Play Bingo": context.user_data["st"] = None; return await send_cards(update, u, db)
    elif txt == "💰 My Balance": context.user_data["st"] = None; return await update.message.reply_text(f"💳 Main Balance: {db[3]:.2f} ETB\n🏆 Withdrawable: {db[4]:.2f} ETB\n🎮 የሳምንቱ ጨዋታዎች: {db[7] or 0}\n👥 የተጋበዙ: {db[6]}", reply_markup=menu_kb())
    elif txt == "➕ Deposit": context.user_data["st"] = None; return await update.message.reply_text("1️⃣ ገንዘብ የሚልኩበትን አካውንት ይምረጡ (ጁምዓ 10:00–2:00 +50% | እሁድ 10:00–2:00 +100% ቦነስ!)፦", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📱 Telebirr", callback_data="dep_m_Telebirr"), InlineKeyboardButton("🏦 CBE", callback_data="dep_m_CBE")]]))
    elif txt == "💸 Withdraw":
        if db[4] < 50.0: return await update.message.reply_text(f"❌ ቢያንስ 50 ETB ያሸነፉት (Withdrawable) ሊኖርዎት ይገባል።\n🏆 ያሸነፉት: {db[4]:.2f} ETB", reply_markup=menu_kb())
        context.user_data["st"] = "WIT"; return await update.message.reply_text(f"💸 Withdraw (ያሸነፉት: {db[4]:.2f} ETB)\nመጠን፣ ባንክ/ቴሌብር እና አካውንት ቁጥር ይላኩ (ምሳሌ: 100 Telebirr 0911223344)")
    elif txt == "👥 Invite": context.user_data["st"] = None; me = (await context.bot.get_me()).username; return await update.message.reply_text("🔗 መጋበዣ ሊንክ (10 ETB ቦነስ):\nhttps://" + f"t.me/{me}?start={u.id}", reply_markup=menu_kb())
    elif txt == "📜 Rules": context.user_data["st"] = None; return await update.message.reply_text("📜 የ LELA BINGO የጨዋታ ህጎች፦\n\n1️⃣ በአንድ ዙር እስከ 4 ካርቴላ መያዝ ይቻላል (መልሰው በመንካት መሰረዝ ይቻላል)።\n2️⃣ ጁምዓ ከቀኑ 10:00 እስከ ምሽቱ 2:00 +50% ቦነስ፣ እሁድ ደግሞ በተመሳሳይ ሰዓት +100% ቦነስ ያገኛሉ!\n3️⃣ በየሳምንቱ ከፍተኛ ጨዋታ ለተጫወቱ 10 ምርጥ ተጫዋቾች የ 9,500 ETB ሽልማት ይከፋፈላል!\n4️⃣ ለ 1 ቁጥር ብቻ ቀርቶት ለተሸነፈ ካርቴላ 30% ተመላሽ ይሆናል።", reply_markup=menu_kb())
    elif txt == "🆘 Help / Support": context.user_data["st"] = None; return await update.message.reply_text(f"🆘 እገዛ ወይም ጥያቄ ካለዎት የደንበኞች አገልግሎትን ያናግሩ፦ @{SUPPORT_USER}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"💬 Support (@{SUPPORT_USER})", url="https://" + f"t.me/{SUPPORT_USER}")]]))
    st = context.user_data.get("st")
    if st == "DEP_AMT":
        if not txt.replace(".", "", 1).isdigit() or float(txt) < 10: return await update.message.reply_text("❌ ቢያንስ 10 ETB በቁጥር ያስገቡ።")
        amt = float(txt); m = context.user_data.get("dep_m", "Telebirr"); rate, btxt = get_bonus_rate()
        context.user_data["dep_a"] = amt; context.user_data["st"] = "DEP_PROOF"
        acc = f"📱 Telebirr: {TELEBIRR} (Murad)" if m == "Telebirr" else f"🏦 CBE: {CBE} (Murad Abaynew)"
        extra = f"\n{btxt}: +{amt*rate:.2f} ETB ቦነስ!" if rate > 0 else ""
        await update.message.reply_text(f"3️⃣ {amt:.2f} ETB ልከው ደረሰኙን (Screenshot/SMS) እዚህ ይላኩ፦{extra}\n\n{acc}")
    elif st == "DEP_PROOF":
        m, amt = context.user_data.get("dep_m", "Telebirr"), context.user_data.get("dep_a", 10); rate, btxt = get_bonus_rate()
        tot = round(amt * (1.0 + rate), 2); context.user_data["st"] = None
        kb = [[InlineKeyboardButton(f"✅ Approve (+{int(tot)} ETB)", callback_data=f"adm_dep_{u.id}_{tot}"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{u.id}")]]
        msg = f"📥 Deposit | {u.first_name} ({u.id})\n🏦 {m} | 💵 {amt} ETB ({btxt or 'No Bonus'} -> Total: {tot} ETB)"
        if update.message.photo: await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=msg, reply_markup=InlineKeyboardMarkup(kb))
        else: await context.bot.send_message(chat_id=ADMIN_ID, text=f"{msg}\n📄 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ ደረሰኝዎ ለአድሚን ተልኳል።", reply_markup=menu_kb())
    elif st == "WIT":
        nums = [float(s) for s in txt.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        if not nums or nums[0] < 50.0 or nums[0] > db[4]: return await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ 50 እስከ {db[4]:.2f} ETB)።")
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton("✅ Paid", callback_data=f"adm_wit_{u.id}_{nums[0]}"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{u.id}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📤 Withdraw: {nums[0]} ETB\n👤 {u.first_name} ({u.id})\n🏦 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል።", reply_markup=menu_kb())
        
