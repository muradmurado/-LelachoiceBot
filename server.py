import os, sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import ContextTypes

WEB_APP_URL = "https://" + "lelachoicebot-2026" + ".onrender.com"
ADMIN_ID = int(os.getenv("ADMIN_ID", "6679706135"))
TELEBIRR = os.getenv("TELEBIRR_NUMBER", "0933219291")
CBE = os.getenv("CBE_ACCOUNT", "1000445170268")
MIN_WITHDRAW = 50.0
def get_user(uid):
    c = sqlite3.connect("lela_bingo.db")
    r = c.execute("SELECT user_id, first_name, phone, balance, win_balance, invited_by, referrals FROM users WHERE user_id=?", (uid,)).fetchone()
    c.close()
    return r
def add_main_balance(uid, d):
    c = sqlite3.connect("lela_bingo.db")
    c.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (d, uid))
    c.commit(); c.close()
def add_win_balance(uid, d):
    c = sqlite3.connect("lela_bingo.db")
    c.execute("UPDATE users SET win_balance=win_balance+? WHERE user_id=?", (d, uid))
    c.commit(); c.close()
def deduct_play_balance(uid, amt):
    u = get_user(uid)
    mb, wb = u[3], u[4]
    if mb >= amt: mb -= amt
    else: wb = max(0.0, wb - (amt - mb)); mb = 0.0
    c = sqlite3.connect("lela_bingo.db")
    c.execute("UPDATE users SET balance=?, win_balance=? WHERE user_id=?", (round(mb, 2), round(wb, 2), uid))
    c.commit(); c.close()
    return round(mb + wb, 2)
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    u = update.effective_user
    db = get_user(u.id)
    if not db:
        inv = int(context.args[0]) if (context.args and context.args[0].isdigit()) else None
        c = sqlite3.connect("lela_bingo.db")
        c.execute("INSERT INTO users VALUES (?, ?, NULL, 0.0, 0.0, ?, 0)", (u.id, u.first_name, inv))
        c.commit(); c.close()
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
    await update.message.reply_text(f"👋 እንኳን ወደ LELA BINGO መጡ {u.first_name}!\n💳 Main Balance: {db[3]:.2f} ETB\n🏆 Withdrawable: {db[4]:.2f} ETB", reply_markup=InlineKeyboardMarkup(kb))
async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if update.message.contact.user_id == u.id:
        db = get_user(u.id)
        if db and not db[2]:
            c = sqlite3.connect("lela_bingo.db")
            c.execute("UPDATE users SET phone=?, balance=balance+10.0 WHERE user_id=?", (update.message.contact.phone_number, u.id))
            if db[5]: c.execute("UPDATE users SET balance=balance+10.0, referrals=referrals+1 WHERE user_id=?", (db[5],))
            c.commit(); c.close()
            await update.message.reply_text("✅ 10.00 ETB ቦነስ ወደ Main Balance ገብቷል! /start ይጫኑ።", reply_markup=ReplyKeyboardRemove())
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    uid, d = q.from_user.id, q.data
    db = get_user(uid)
    if not db: return await q.message.reply_text("መጀመሪያ /start ይጫኑ።")
    if d == "bal":
        await q.message.reply_text(f"💳 Main Balance: {db[3]:.2f} ETB\n🏆 Withdrawable: {db[4]:.2f} ETB\n👥 የተጋበዙ: {db[6]}")
    elif d == "dep":
        kb = [[InlineKeyboardButton("📱 Telebirr", callback_data="dep_m_Telebirr"), InlineKeyboardButton("🏦 CBE", callback_data="dep_m_CBE")]]
        await q.message.reply_text("1️⃣ ገንዘብ የሚልኩበትን አካውንት ይምረጡ፦", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("dep_m_"):
        m = d.split("_")[2]; context.user_data["dep_m"] = m; context.user_data["st"] = "DEP_AMT"
        kb = [[InlineKeyboardButton("10", callback_data="dep_a_10"), InlineKeyboardButton("20", callback_data="dep_a_20"), InlineKeyboardButton("50", callback_data="dep_a_50"), InlineKeyboardButton("100", callback_data="dep_a_100")], [InlineKeyboardButton("200", callback_data="dep_a_200"), InlineKeyboardButton("300", callback_data="dep_a_300"), InlineKeyboardButton("500", callback_data="dep_a_500")]]
        await q.message.reply_text(f"2️⃣ በ {m} የሚያስገቡትን መጠን ይምረጡ (ወይም በቁጥር ይጻፉ)፦", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("dep_a_"):
        amt = float(d.split("_")[2]); m = context.user_data.get("dep_m", "Telebirr")
        context.user_data["dep_a"] = amt; context.user_data["st"] = "DEP_PROOF"
        acc = f"📱 Telebirr: {TELEBIRR} (Murad)" if m == "Telebirr" else f"🏦 CBE: {CBE} (Murad Abaynew)"
        await q.message.reply_text(f"3️⃣ {amt:.2f} ETB ወደሚከተለው አካውንት ልከው ደረሰኙን (Screenshot/SMS) እዚህ ይላኩ፦\n\n{acc}")
    elif d == "wit":
        if db[4] < MIN_WITHDRAW: return await q.message.reply_text(f"❌ ቢያንስ {MIN_WITHDRAW} ETB ያሸነፉት (Withdrawable) ሊኖርዎት ይገባል።\n🏆 ያሸነፉት: {db[4]:.2f} ETB")
        context.user_data["st"] = "WIT"
        await q.message.reply_text(f"💸 Withdraw (ያሸነፉት: {db[4]:.2f} ETB)\nመጠን፣ ባንክ/ቴሌብር እና አካውንት ቁጥር ይላኩ (ምሳሌ: 100 Telebirr 0911223344)")
    elif d == "inv":
        me = (await context.bot.get_me()).username
        await q.message.reply_text("🔗 መጋበዣ ሊንክ (10 ETB ቦነስ):\nhttps://" + "t.me/" + f"{me}?start={uid}")
    elif d.startswith("adm_dep_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_"); add_main_balance(int(tid), float(amt))
        msg = f"✅ Approved! +{amt} ETB ለ {tid} ተጨምሯል።"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
        await context.bot.send_message(chat_id=int(tid), text=f"✅ ያስገቡት {amt} ETB ወደ Main Balance ገብቷል! /start ይጫኑ።")
    elif d.startswith("adm_rej_") and uid == ADMIN_ID:
        msg = "❌ Rejected!"
        await (q.edit_message_caption(caption=msg) if q.message.caption else q.edit_message_text(text=msg))
    elif d.startswith("adm_wit_") and uid == ADMIN_ID:
        _, _, tid, amt = d.split("_"); add_win_balance(int(tid), -float(amt))
        await q.edit_message_text(text=f"✅ Paid! {amt} ETB ከ {tid} ተቀንሷል።")
        await context.bot.send_message(chat_id=int(tid), text=f"✅ የጠየቁት {amt} ETB ተልኳል!")
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u, st = update.effective_user, context.user_data.get("st")
    if st == "DEP_AMT":
        txt = (update.message.text or "").strip()
        if not txt.replace(".", "", 1).isdigit() or float(txt) < 10: return await update.message.reply_text("❌ ቢያንስ 10 ETB በቁጥር ያስገቡ።")
        amt = float(txt); m = context.user_data.get("dep_m", "Telebirr")
        context.user_data["dep_a"] = amt; context.user_data["st"] = "DEP_PROOF"
        acc = f"📱 Telebirr: {TELEBIRR} (Murad)" if m == "Telebirr" else f"🏦 CBE: {CBE} (Murad Abaynew)"
        await update.message.reply_text(f"3️⃣ {amt:.2f} ETB ልከው ደረሰኙን (Screenshot/SMS) እዚህ ይላኩ፦\n\n{acc}")
    elif st == "DEP_PROOF":
        m, amt = context.user_data.get("dep_m", "Telebirr"), context.user_data.get("dep_a", 10)
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton(f"✅ Approve (+{int(amt)})", callback_data=f"adm_dep_{u.id}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{u.id}")]]
        txt = f"📥 Deposit | {u.first_name} ({u.id})\n🏦 {m} | 💵 {amt} ETB"
        if update.message.photo: await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id, caption=txt, reply_markup=InlineKeyboardMarkup(kb))
        else: await context.bot.send_message(chat_id=ADMIN_ID, text=f"{txt}\n📄 {update.message.text}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ ደረሰኝዎ ለአድሚን ተልኳል።")
    elif st == "WIT":
        txt = update.message.text or ""
        nums = [float(s) for s in txt.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        db = get_user(u.id)
        if not nums or nums[0] < MIN_WITHDRAW or nums[0] > db[4]: return await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ {MIN_WITHDRAW} እስከ {db[4]:.2f} ETB)።")
        context.user_data["st"] = None
        kb = [[InlineKeyboardButton("✅ Paid", callback_data=f"adm_wit_{u.id}_{nums[0]}"), InlineKeyboardButton("❌", callback_data=f"adm_rej_{u.id}")]]
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📤 Withdraw: {nums[0]} ETB\n👤 {u.first_name} ({u.id})\n🏦 {txt}", reply_markup=InlineKeyboardMarkup(kb))
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል።")
import os, json, random, asyncio, sqlite3
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from bot_handlers import get_user, add_main_balance, add_win_balance, deduct_play_balance, start, handle_contact, button_handler, message_handler

BOT_TOKEN = os.getenv("BOT_TOKEN", "9252859600:AAFhZ7mI2fcHihAxN__vIuiptxArVEEVgQ8")
ALLOWED_BETS = [10, 20, 30, 50, 100]
def init_db():
    c = sqlite3.connect("lela_bingo.db")
    c.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, first_name TEXT, phone TEXT, balance REAL DEFAULT 0.0, win_balance REAL DEFAULT 0.0, invited_by INTEGER, referrals INTEGER DEFAULT 0)")
    try: c.execute("ALTER TABLE users ADD COLUMN win_balance REAL DEFAULT 0.0")
    except Exception: pass
    c.commit(); c.close()
def generate_card(cid: int):
    rng = random.Random(cid)
    cols = [rng.sample(range(r[0], r[1] + 1), 5) for r in [(1,15),(16,30),(31,45),(46,60),(61,75)]]
    g = [[cols[c][r] for c in range(5)] for r in range(5)]
    g[2][2] = 0
    return g
def get_lines(cid: int):
    g = generate_card(cid)
    return [[g[i][c] for c in range(5)] for i in range(5)] + [[g[r][i] for r in range(5)] for i in range(5)] + [[g[i][i] for i in range(5)], [g[i][4-i] for i in range(5)]]
class BingoRoom:
    def __init__(self, bet: int):
        self.bet, self.phase, self.timer, self.taken, self.called, self.pool, self.winners, self.clients = float(bet), "SELECTING", 30, {}, [], [], [], set()
 async def broadcast(self, d: dict):
        msg, dead = json.dumps(d), set()
        for ws in self.clients:
            try: await ws.send_text(msg)
            except Exception: dead.add(ws)
        self.clients -= dead
def state(self):
        return {"type": "STATE", "bet_amount": self.bet, "phase": self.phase, "timer": self.timer, "taken_cards": list(self.taken.keys()), "players_count": len(set(v["user_id"] for v in self.taken.values())), "cards_count": len(self.taken), "prize_pool": round(len(self.taken)*self.bet*0.8, 2), "called_numbers": self.called, "winners": self.winners}
async def game_loop(self):
        while True:
            self.phase, self.taken, self.called, self.winners = "SELECTING", {}, [], []
            for t in range(30, 0, -1):
                self.timer = t; await self.broadcast(self.state()); await asyncio.sleep(1)
            if not self.taken: continue
            self.phase, self.pool = "PLAYING", list(range(1, 76))
            random.shuffle(self.pool); await self.broadcast(self.state())
            while self.pool and not self.winners:
                await asyncio.sleep(3)
                if self.winners: break
                self.called.append(self.pool.pop()); await self.broadcast(self.state())
            if self.winners:
                await asyncio.sleep(2)
                share = round((len(self.taken)*self.bet*0.8)/len(self.winners), 2)
                w_cids = set()
                for w in self.winners: w["prize"] = share; add_win_balance(w["user_id"], share); w_cids.add(w["card_id"])
                cset, ref = set(self.called) | {0}, round(self.bet*0.3, 2)
                for cid, h in self.taken.items():
                    if cid not in w_cids and any(sum(1 for n in ln if n in cset) == 4 for ln in get_lines(cid)):
                        add_main_balance(h["user_id"], ref)
                        try: await tg_app.bot.send_message(chat_id=h["user_id"], text=f"🎁 ካርቴላ #{cid} ለ 1 ቁጥር ብቻ ስለቀረዎት 30% ({ref:.2f} ETB) ወደ Main Balance ተመላሽ ሆኖልዎታል!")
                        except Exception: pass
                await self.broadcast(self.state())
            await asyncio.sleep(6)
rooms = {b: BingoRoom(b) for b in ALLOWED_BETS}
tg_app = Application.builder().token(BOT_TOKEN).build()
tg_app.add_handler(CommandHandler("start", start))
tg_app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
tg_app.add_handler(CallbackQueryHandler(button_handler))
tg_app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, message_handler))
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    for r in rooms.values(): asyncio.create_task(r.game_loop())
    await tg_app.initialize(); await tg_app.start(); await tg_app.updater.start_polling()
    yield
    await tg_app.updater.stop(); await tg_app.stop(); await tg_app.shutdown()
app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
@app.get("/")
async def serve_index(): return FileResponse("index.html")
@app.websocket("/ws/{bet}")
async def ws_ep(ws: WebSocket, bet: int):
    if bet not in rooms: return await ws.close()
    rm = rooms[bet]; await ws.accept(); rm.clients.add(ws); await ws.send_text(json.dumps(rm.state()))
    try:
        while True:
            d = json.loads(await ws.receive_text())
            act, uid = d.get("action"), int(d.get("user_id", 0))
            if act == "GET_USER":
                u = get_user(uid)
                await ws.send_text(json.dumps({"type": "USER_INFO", "balance": round(u[3]+u[4], 2) if u else 0.0}))
            elif act == "SELECT_CARD" and rm.phase == "SELECTING":
                cid = int(d.get("card_id", 0))
                if 1 <= cid <= 700 and cid not in rm.taken:
                    if len([c for c, i in rm.taken.items() if i["user_id"] == uid]) >= 4:
                        await ws.send_text(json.dumps({"type": "ERROR", "code": "MAX_4"})); continue
                    u = get_user(uid)
                    if not u or (u[3]+u[4]) < rm.bet:
                        await ws.send_text(json.dumps({"type": "ERROR", "code": "NO_BAL"})); continue
                    nb = deduct_play_balance(uid, rm.bet)
                    rm.taken[cid] = {"user_id": uid, "name": u[1]}
                    await ws.send_text(json.dumps({"type": "CARD_CONFIRMED", "card_id": cid, "grid": generate_card(cid), "new_balance": nb}))
                    await rm.broadcast(rm.state())
            elif act == "CLAIM_BINGO" and rm.phase == "PLAYING":
                cid = int(d.get("card_id", 0)); h = rm.taken.get(cid)
                if h and h["user_id"] == uid and not any(w["card_id"] == cid for w in rm.winners):
                    cset = set(rm.called) | {0}
                    if any(all(n in cset for n in ln) for ln in get_lines(cid)):
                        est = round((len(rm.taken)*rm.bet*0.8)/(len(rm.winners)+1), 2)
                        rm.winners.append({"user_id": uid, "name": h["name"], "card_id": cid, "prize": est})
                        await rm.broadcast(rm.state())
                    else: await ws.send_text(json.dumps({"type": "ERROR", "code": "NOT_BINGO"}))
    except WebSocketDisconnect: rm.clients.discard(ws)
    
