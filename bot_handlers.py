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
    row = conn.execute("SELECT user_id, first_name, phone, balance, win_balance, invited_by, referrals FROM users WHERE user_id = ?", (uid,)).fetchone()
    conn.close()
    return row

def add_main_balance(uid, delta):
    conn = sqlite3.connect("lela_bingo.db")
    conn.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (delta, uid))
    conn.commit()
    conn.close()

def add_win_balance(uid, delta):
    conn = sqlite3.connect("lela_bingo.db")
    conn.execute("UPDATE users SET win_balance = win_balance + ? WHERE user_id = ?", (delta, uid))
    conn.commit()
    conn.close()

def deduct_play_balance(uid, amount):
    u = get_user(uid)
    main_b, win_b = u[3], u[4]
    if main_b >= amount:
        main_b -= amount
    else:
        rem = amount - main_b
        main_b = 0.0
        win_b = max(0.0, win_b - rem)
    conn = sqlite3.connect("lela_bingo.db")
    conn.execute("UPDATE users SET balance = ?, win_balance = ? WHERE user_id = ?", (round(main_b, 2), round(win_b, 2), uid))
    conn.commit()
    conn.close()
    return round(main_b + win_b, 2)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    u = update.effective_user
    db = get_user(u.id)
    if not db:
        inv = int(context.args[0]) if (context.args and context.args[0].isdigit()) else None
        conn = sqlite3.connect("lela_bingo.db")
        conn.execute("INSERT INTO users (user_id, first_name, balance, win_balance, invited_by) VALUES (?, ?, 0.0, 0.0, ?)", (u.id, u.first_name, inv))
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
    await update.message.reply_text(
        f"👋 እንኳን ወደ LELA BINGO መጡ {u.first_name}!\n"
        f"💳 Main Balance (መጫወቻ): {db[3]:.2f} ETB\n"
        f"🏆 Withdrawable (ያሸነፉት): {db[4]:.2f} ETB\n"
        f"🎯 መጫወት የሚፈልጉትን የብር መጠን ይምረጡ፦",
        reply_markup=InlineKeyboardMarkup(kb)
    )
async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if update.message.contact.user_id == u.id:
        db = get_user(u.id)
        if db and not db[2]:
            conn = sqlite3.connect("lela_bingo.db")
            conn.execute("UPDATE users SET phone = ?, balance = balance + 10.0 WHERE user_id = ?", (update.message.contact.phone_number, u.id))
            if db[5]:
                conn.execute("UPDATE users SET balance = balance + 10.0, referrals = referrals + 1 WHERE user_id = ?", (db[5],))
            conn.commit()
            conn.close()
            await update.message.reply_text("✅ 10.00 ETB ቦነስ ወደ Main Balance ገብቷል! /start ይጫኑ።", reply_markup=ReplyKeyboardRemove())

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
        await q.message.reply_text(
            f"💰 የሂሳብ ዝርዝር\n\n"
            f"💳 Main Balance (Deposit/ቦነስ): {db[3]:.2f} ETB\n"
            f"🏆 Withdrawable (ያሸነፉት ብቻ): {db[4]:.2f} ETB\n"
            f"👥 የተጋበዙ: {db[6]}"
        )

    elif d == "dep":
        kb = [[InlineKeyboardButton("📱 Telebirr", callback_data="dep_m_Telebirr"), InlineKeyboardButton("🏦 CBE (ንግድ ባንክ)", callback_data="dep_m_CBE")]]
        await q.message.reply_text("1️⃣ መጀመሪያ ገንዘብ የሚልኩበትን አካውንት ይምረጡ፦", reply_markup=InlineKeyboardMarkup(kb))

    elif d.startswith("dep_m_"):
        method = d.split("_")[2]
        context.user_data["dep_method"] = method
        kb = [
            [InlineKeyboardButton("10 ETB", callback_data="dep_a_10"), InlineKeyboardButton("20 ETB", callback_data="dep_a_20"), InlineKeyboardButton("30 ETB", callback_data="dep_a_30"), InlineKeyboardButton("50 ETB", callback_data="dep_a_50")],
            [InlineKeyboardButton("100 ETB", callback_data="dep_a_100"), InlineKeyboardButton("200 ETB", callback_data="dep_a_200"), InlineKeyboardButton("300 ETB", callback_data="dep_a_300"), InlineKeyboardButton("500 ETB", callback_data="dep_a_500")]
        ]
        await q.message.reply_text(f"2️⃣ በ {method} የሚያስገቡትን የብር መጠን ይምረጡ (ወይም በቁጥር ይጻፉ)፦", reply_markup=InlineKeyboardMarkup(kb))
        context.user_data["state"] = "WAIT_DEP_AMOUNT"

    elif d.startswith("dep_a_"):
        amt = float(d.split("_")[2])
        method = context.user_data.get("dep_method", "Telebirr")
        context.user_data["dep_amount"] = amt
        context.user_data["state"] = "WAIT_DEPOSIT_PROOF"
        acc_info = f"📱 Telebirr: {TELEBIRR_NUMBER} ({TELEBIRR_NAME})" if method == "Telebirr" else f"🏦 CBE: {CBE_ACCOUNT} ({CBE_NAME})"
        await q.message.reply_text(f"3️⃣ {amt:.2f} ETB ወደሚከተለው አካውንት ይላኩና ደረሰኙን (Screenshot ወይም SMS) እዚህ ይላኩ፦\n\n{acc_info}")

    elif d == "wit":
        if db[4] < MIN_WITHDRAW:
            await q.message.reply_text(
                f"❌ ገንዘብ ለማውጣት ቢያንስ {MIN_WITHDRAW} ETB ያሸነፉት (Withdrawable) ሊኖርዎት ይገባል።\n"
                f"🏆 ያሸነፉት ሂሳብ: {db[4]:.2f} ETB\n"
                f"*(Deposit የተደረገ ገንዘብ ሳይጫወቱበት አይወጣም)*"
            )
            return
        context.user_data["state"] = "WAIT_WITHDRAW"
        await q.message.reply_text(f"💸 Withdraw (ያሸነፉት: {db[4]:.2f} ETB)\nመጠን፣ ባንክ/ቴሌብር እና አካውንት ቁጥር ጽፈው ይላኩ (ምሳሌ: 100 Telebirr 0911223344)")

    elif d == "inv":
        me = (await context.bot.get_me()).username
        link = "https://" + "t.me/" + f"{me}?start={uid}"
        await q.message.reply_text(f"🔗 መጋበዣ ሊንክ (10 ETB ቦነስ):\n{link}")

    elif d.startswith("adm_dep_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_")
        add_main_balance(int(tid), float(amt))
        msg = f"✅ Approved! +{amt} ETB ለ {tid} (Main Balance) ተጨምሯል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
        await context.bot.send_message(chat_id=int(tid), text=f"✅ ያስገቡት {amt} ETB ተረጋግጦ ወደ Main Balance ገብቷል! /start ይጫኑ።")

    elif d.startswith("adm_rej_") and uid == ADMIN_ID:
        tid = int(d.split("_")[2])
        msg = f"❌ Rejected! ለ {tid} ውድቅ ተደርጓል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))

    elif d.startswith("adm_wit_ok_") and uid == ADMIN_ID:
        _, _, _, tid, amt = d.split("_")
        add_win_balance(int(tid), -float(amt))
        await q.edit_message_text(text=f"✅ Withdraw Paid! {amt} ETB ከ {tid} (Withdrawable) ተቀንሷል።")
        await context.bot.send_message(chat_id=int(tid), text=f"✅ የጠየቁት {amt} ETB ወጪ ተደርጎ ወደ አካውንትዎ ተልኳል!")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    st = context.user_data.get("state")

    if st == "WAIT_DEP_AMOUNT":
        txt = (update.message.text or "").strip()
        if not txt.replace(".", "", 1).isdigit() or float(txt) < 10:
            await update.message.reply_text("❌ እባክዎ ቢያንስ 10 ETB በቁጥር ያስገቡ።")
            return
        amt = float(txt)
        method = context.user_data.get("dep_method", "Telebirr")
        context.user_data["dep_amount"] = amt
        context.user_data["state"] = "WAIT_DEPOSIT_PROOF"
        acc_info = f"📱 Telebirr: {TELEBIRR_NUMBER} ({TELEBIRR_NAME})" if method == "Telebirr" else f"🏦 CBE: {CBE_ACCOUNT} ({CBE_NAME})"
        await update.message.reply_text(f"3️⃣ {amt:.2f} ETB ወደሚከተለው አካውንት ይላኩና ደረሰኙን (Screenshot ወይም SMS) እዚህ ይላኩ፦\n\n{acc_info}")

    elif st == "WAIT_DEPOSIT_PROOF":
        method = context.user_data.get("dep_method", "Telebirr")
        amt = context.user_data.get("dep_amount", 10)
        context.user_data["state"] = None
        kb = [[InlineKeyboardButton(f"✅ Approve (+{int(amt)} ETB)", callback_data=f"adm_dep_{u.id}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{u.id}")]]
        txt = f"📥 Deposit | {u.first_name} ({u.id})\n🏦 አካውንት: {method}\n💵 መጠን: {amt} ETB"
        if update.message.photo:
            await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=txt, reply_markup=InlineKeyboardMarkup(kb))
        else:
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"{txt}\n📄 {update.message.text}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ ደረሰኝዎ ለአድሚን ተልኳል፤ ሲረጋገጥ ወደ Main Balance ይጨመራል።")

    elif st == "WAIT_WITHDRAW":
        txt = update.message.text or ""
        nums = [float(s) for s in txt.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        db = get_user(u.id)
        if not nums or nums[0] < MIN_WITHDRAW or nums[0] > db[4]:
            await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ {MIN_WITHDRAW} እስከ {db[4]:.2f} ETB)።")
            return
        context.user_data["state"] = None
        kb = [[InlineKeyboardButton("✅ Paid", callback_data=f"adm_wit_ok_{u.id}_{nums[0]}"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{u.id}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📤 Withdraw: {nums[0]} ETB\n👤 {u.first_name} ({u.id})\n🏦 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል።")
        
