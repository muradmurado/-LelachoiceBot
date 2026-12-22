python
import os
import json
import random
import asyncio
import sqlite3
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    WebAppInfo, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9252859600:AAG7jHkhOmGYvXJAbElwGnZsEHFuXzKAQCc")
WEB_APP_URL = "https://lelachoicebot-2026.onrender.com"
SUPPORT_USERNAME = "its_mudad"
ADMIN_ID = 6679706135

TELEBIRR_NUMBER = "0933219291"
TELEBIRR_NAME = "Murad"
CBE_ACCOUNT = "1000445170268"
CBE_NAME = "Murad Abaynew"

ALLOWED_BETS = [10, 20, 30, 50, 100]
MIN_WITHDRAW = 50.0
MAX_CARDS_PER_USER = 4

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

def update_balance(user_id, delta):
    conn = sqlite3.connect("lela_bingo.db")
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (delta, user_id))
    conn.commit()
    conn.close()
  
def generate_card(card_id: int):
    rng = random.Random(card_id)
    ranges = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]
    cols = [rng.sample(range(r[0], r[1] + 1), 5) for r in ranges]
    grid = [[cols[c][r] for c in range(5)] for r in range(5)]
    grid[2][2] = 0
    return grid

def check_bingo_win(card_id: int, called_set: set):
    grid = generate_card(card_id)
    called_set.add(0)
    for i in range(5):
        if all(grid[i][c] in called_set for c in range(5)):
            return True
        if all(grid[r][i] in called_set for r in range(5)):
            return True
    if all(grid[i][i] in called_set for i in range(5)):
        return True
    if all(grid[i][4 - i] in called_set for i in range(5)):
        return True
    return False

class BingoRoom:
    def __init__(self, bet_amount: int):
        self.bet_amount = float(bet_amount)
        self.phase = "SELECTING"
        self.timer = 30
        self.taken_cards = {}
        self.called_numbers = []
        self.pool = []
        self.winner = None
        self.clients = set()

    async def broadcast(self, data: dict):
        msg = json.dumps(data)
        dead = set()
        for ws in self.clients:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.add(ws)
        self.clients -= dead
      
    def get_state(self):
        prize_pool = len(self.taken_cards) * self.bet_amount * 0.80
        unique_players = len(set(v["user_id"] for v in self.taken_cards.values()))
        return {
            "type": "STATE",
            "bet_amount": self.bet_amount,
            "phase": self.phase,
            "timer": self.timer,
            "taken_cards": list(self.taken_cards.keys()),
            "players_count": unique_players,
            "cards_count": len(self.taken_cards),
            "prize_pool": round(prize_pool, 2),
            "called_numbers": self.called_numbers,
            "winner": self.winner
        }

    async def game_loop(self):
        while True:
            self.phase = "SELECTING"
            self.taken_cards.clear()
            self.called_numbers.clear()
            self.winner = None
            for t in range(30, 0, -1):
                self.timer = t
                await self.broadcast(self.get_state())
                await asyncio.sleep(1)

            if len(self.taken_cards) < 1:
                continue

            self.phase = "PLAYING"
            self.pool = list(range(1, 76))
            random.shuffle(self.pool)
            await self.broadcast(self.get_state())

            while self.pool and not self.winner:
                await asyncio.sleep(3)
                if self.winner:
                    break
                num = self.pool.pop()
                self.called_numbers.append(num)
                await self.broadcast(self.get_state())

            await asyncio.sleep(7)

rooms = {bet: BingoRoom(bet) for bet in ALLOWED_BETS}
tg_app = Application.builder().token(BOT_TOKEN).build()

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
        [InlineKeyboardButton("💸 Withdraw", callback_data="wit"), InlineKeyboardButton("👥 Invite", callback_data="inv")],
        [InlineKeyboardButton("📞 Support / እገዛ", url=f"https://t.me{SUPPORT_USERNAME}")]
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
        await query.message.reply_text(
            f"💰 **የእርስዎ ሂሳብ**\n\n"
            f"👤 ስም: {db_user[1]}\n"
            f"💵 ቀሪ ሂሳብ: **{db_user[3]:.2f} ETB**\n"
            f"👥 የጋበዟቸው ሰዎች: **{db_user[5]}**",
            parse_mode="Markdown"
        )

    elif data == "dep":
        context.user_data["state"] = "WAIT_DEPOSIT"
        await query.message.reply_text(
            f"➕ **ገንዘብ ለማስገባት (Deposit)**\n\n"
            f"ከታች ባሉት አካውንቶች ገንዘብ ካስገቡ በኋላ **የደረሰኝ ፎቶ (Screenshot)** ወይም **የSMS መልዕክቱን** እዚህ ይላኩ፦\n\n"
            f"📱 **Telebirr:** `{TELEBIRR_NUMBER}` ({TELEBIRR_NAME})\n"
            f"🏦 **CBE:** `{CBE_ACCOUNT}` ({CBE_NAME})\n\n"
            f"*(ዝቅተኛው ማስገቢያ 10 ETB ነው)*",
            parse_mode="Markdown"
        )elif data == "dep":
        context.user_data["state"] = "WAIT_DEPOSIT"
        await query.message.reply_text(
            f"➕ **ገንዘብ ለማስገባት (Deposit)**\n\n"
            f"ከታች ባሉት አካውንቶች ገንዘብ ካስገቡ በኋላ **የደረሰኝ ፎቶ (Screenshot)** ወይም **የSMS መልዕክቱን** እዚህ ይላኩ፦\n\n"
            f"📱 **Telebirr:** `{TELEBIRR_NUMBER}` ({TELEBIRR_NAME})\n"
            f"🏦 **CBE:** `{CBE_ACCOUNT}` ({CBE_NAME})\n\n"
            f"*(ዝቅተኛው ማስገቢያ 10 ETB ነው)*",
            parse_mode="Markdown"
        )

    elif data == "wit":
        if db_user[3] < MIN_WITHDRAW:
            await query.message.reply_text(
                f"❌ ገንዘብ ለማውጣት ቢያንስ **{MIN_WITHDRAW:.2f} ETB** ሊኖርዎት ይገባል።\n"
                f"💵 የእርስዎ ቀሪ ሂሳብ: **{db_user[3]:.2f} ETB**",
                parse_mode="Markdown"
            )
            return
        context.user_data["state"] = "WAIT_WITHDRAW"
        await query.message.reply_text(
            f"💸 **ገንዘብ ለማውጣት (Withdraw)**\n\n"
            f"💵 ያለዎት ሂሳብ: **{db_user[3]:.2f} ETB**\n\n"
            f"እባክዎ **የሚያወጡትን መጠን**፣ **የባንክ/ቴሌብር ስም** እና **አካውንት/ስልክ ቁጥር** አንድ ላይ ጽፈው ይላኩ፦\n"
            f"*(ምሳሌ: 100 ETB Telebirr 0911223344)*",
            parse_mode="Markdown"
        )

    elif data == "inv":
        bot_username = (await context.bot.get_me()).username
        ref_link = f"https://t.me{bot_username}?start={user_id}"
        await query.message.reply_text(
            f"👥 **ጓደኞችዎን ይጋብዙና 10 ETB ያግኙ!**\n\n"
            f"በእርስዎ ሊንክ ተመዝግቦ ስልክ ቁጥሩን ላረጋገጠ እያንዳንዱ ሰው **10.00 ETB** ቦነስ ያገኛሉ!\n\n"
            f"🔗 የእርስዎ መጋበዣ ሊንክ:\n`{ref_link}`",
            parse_mode="Markdown"
        )elif data.startswith("adm_dep_"):
        if user_id != ADMIN_ID:
            return
        parts = data.split("_")
        target_id = int(parts[2])
        amount = float(parts[3])
        update_balance(target_id, amount)
        msg_done = f"✅ Approved! +{amount} ETB ለተጠቃሚ {target_id} ተጨምሯል።"
        if query.message.caption:
            await query.edit_message_caption(caption=msg_done)
        else:
            await query.edit_message_text(text=msg_done)
        try:
            await context.bot.send_message(chat_id=target_id, text=f"✅ ያስገቡት **{amount:.2f} ETB** ተረጋግጦ ወደ ሂሳብዎ ገብቷል! /start ይጫኑ።", parse_mode="Markdown")
        except Exception:
            pass

    elif data.startswith("adm_rej_"):
        if user_id != ADMIN_ID:
            return
        target_id = int(data.split("_")[2])
        msg_rej = f"❌ Rejected! ለተጠቃሚ {target_id} ውድቅ ተደርጓል።"
        if query.message.caption:
            await query.edit_message_caption(caption=msg_rej)
        else:
            await query.edit_message_text(text=msg_rej)
        try:
            await context.bot.send_message(chat_id=target_id, text="❌ የላኩት የክፍያ ማረጋገጫ ተቀባይነት አላገኘም። እባክዎ ትክክለኛውን ደረሰኝ ይላኩ።")
        except Exception:
            pass

    elif data.startswith("adm_wit_ok_"):
        if user_id != ADMIN_ID:
            return
        parts = data.split("_")
        target_id = int(parts[3])
        amount = float(parts[4])
        update_balance(target_id, -amount)
        await query.edit_message_text(text=f"✅ Withdraw Paid! {amount} ETB ከተጠቃሚ {target_id} ሂሳብ ተቀንሷል።")
        try:
            await context.bot.send_message(chat_id=target_id, text=f"✅ የጠየቁት **{amount:.2f} ETB** ወጪ ተደርጎ ወደ አካውንትዎ ተልኳል!", parse_mode="Markdown")
        except Exception:
            pass

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    state = context.user_data.get("state")

    if state == "WAIT_DEPOSIT":
        context.user_data["state"] = None
        kb = [
          [
                InlineKeyboardButton("✅ +10 ETB", callback_data=f"adm_dep_{user.id}_10"),
                InlineKeyboardButton("✅ +20 ETB", callback_data=f"adm_dep_{user.id}_20"),
                InlineKeyboardButton("✅ +30 ETB", callback_data=f"adm_dep_{user.id}_30")
            ],
            [
                InlineKeyboardButton("✅ +50 ETB", callback_data=f"adm_dep_{user.id}_50"),
                InlineKeyboardButton("✅ +100 ETB", callback_data=f"adm_dep_{user.id}_100"),
                InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{user.id}")
            ]
        ]
        admin_text = f"📥 **አዲስ የDeposit ጥያቄ**\n👤 ስም: {user.first_name}\n🆔 ID: `{user.id}`"
        if update.message.photo:
            await context.bot.send_photo(
                chat_id=ADMIN_ID,
                photo=update.message.photo[-1].file_id,
                caption=admin_text,
                reply_markup=InlineKeyboardMarkup(kb),
                parse_mode="Markdown"
            )
        else:
            msg_txt = update.message.text or "No text"
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"{admin_text}\n📄 መልዕክት:\n{msg_txt}",
                reply_markup=InlineKeyboardMarkup(kb),
                parse_mode="Markdown"
            )
        await update.message.reply_text("⏳ የክፍያ ማረጋገጫዎ ለአድሚን ተልኳል፤ እንደተረጋገጠ ሂሳብዎ ይጨመራል።")

    elif state == "WAIT_WITHDRAW":
        text = update.message.text or ""
        nums = [float(s) for s in text.replace("ETB", "").split() if s.replace(".", "", 1).isdigit()]
        db_user = get_user(user.id)
        if not nums:
            await update.message.reply_text("❌ እባክዎ የሚያወጡትን የገንዘብ መጠን በቁጥር ያካትቱ (ምሳሌ: `100 Telebirr 0911223344`)።", parse_mode="Markdown")
            return
        amount = nums[0]
        if amount < MIN_WITHDRAW or amount > db_user[3]:
            await update.message.reply_text(f"❌ ትክክለኛ መጠን ያስገቡ (ከ {MIN_WITHDRAW} እስከ {db_user[3]:.2f} ETB)።")
            return

        context.user_data["state"] = None
        kb = [[
            InlineKeyboardButton("✅ Paid (Approve)", callback_data=f"adm_wit_ok_{user.id}_{amount}"),
            InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{user.id}")
        ]]
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"📤 **አዲስ የWithdraw ጥያቄ**\n👤 ስም: {user.first_name}\n🆔 ID: `{user.id}`\n💵 መጠን: **{amount} ETB**\n🏦 ዝርዝር: {text}",
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown"
        )
        await update.message.reply_text("⏳ የWithdraw ጥያቄዎ ተልኳል፤ በጥቂት ደቂቃዎች ውስጥ ወደ አካውንትዎ ይላካል።")
      tg_app.add_handler(CommandHandler("start", start))
tg_app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
tg_app.add_handler(CallbackQueryHandler(button_handler))
tg_app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, message_handler))

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    for r in rooms.values():
        asyncio.create_task(r.game_loop())
    await tg_app.initialize()
    await tg_app.start()
    await tg_app.updater.start_polling()
    yield
    await tg_app.updater.stop()
    await tg_app.stop()
    await tg_app.shutdown()

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/")
async def serve_index():
    return FileResponse("index.html")

@app.websocket("/ws/{bet_amount}")
async def websocket_endpoint(websocket: WebSocket, bet_amount: int):
    if bet_amount not in rooms:
        await websocket.close()
        return

    room = rooms[bet_amount]
    await websocket.accept()
    room.clients.add(websocket)
    await websocket.send_text(json.dumps(room.get_state()))

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            action = data.get("action")
            user_id = int(data.get("user_id", 0))

            if action == "GET_USER":
                user = get_user(user_id)
                bal = round(user[3], 2) if user else 0.0
                await websocket.send_text(json.dumps({"type": "USER_INFO", "balance": bal}))

            elif action == "SELECT_CARD" and room.phase == "SELECTING":
                card_id = int(data.get("card_id", 0))
                if 1 <= card_id <= 700 and card_id not in room.taken_cards:
                    user_cards = [cid for cid, info in room.taken_cards.items() if info["user_id"] == user_id]
                    if len(user_cards) >= MAX_CARDS_PER_USER:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "MAX_4"}))
                        continue

                    user = get_user(user_id)
