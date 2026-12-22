import os
import json
import random
import asyncio
import sqlite3
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    WebAppInfo, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

# ================= 1. ማስተካከያ (SETTINGS) =================
BOT_TOKEN = "9252859600:AAG7jHkhOmGYvXJAbElwGnZsEHFuXzKAQCc"
WEB_APP_URL = "http://t.me/LelachoiceBot/myapp"
SUPPORT_USERNAME = "its-mudad"
ADMIN_ID = 6679706135

TELEBIRR_NUMBER = "0933219291"
TELEBIRR_NAME = "Murad"
CBE_ACCOUNT = "1000445170268"
CBE_NAME = "Murad Abaynew"
BET_AMOUNT = 10.0  # የአንድ ካርቴላ ዋጋ (10 ETB)
MAX_CARDS_PER_USER = 4  # አንድ ሰው የሚይዘው ከፍተኛ ካርቴላ
# ===========================================================

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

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

# ================= 2. የጨዋታ ክፍል (MULTIPLAYER ROOM) =================
class BingoRoom:
    def __init__(self):
        self.phase = "SELECTING"
        self.timer = 30
        self.taken_cards = {}  # {card_id: {"user_id": int, "name": str}}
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
        prize_pool = len(self.taken_cards) * BET_AMOUNT * 0.80
        unique_players = len(set(v["user_id"] for v in self.taken_cards.values()))
        return {
            "type": "STATE",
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

room = BingoRoom()

@app.get("/")
async def health():
    return {"status": "LELA BINGO Active", "cards": len(room.taken_cards)}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    room.clients.add(websocket)
    await websocket.send_text(json.dumps(room.get_state()))
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            action = data.get("action")
            user_id = int(data.get("user_id", 0))

            # ካርቴላ መምረጥ (እስከ 4 ካርቴላ ብቻ)
            if action == "SELECT_CARD" and room.phase == "SELECTING":
                card_id = int(data.get("card_id", 0))
                if 1 <= card_id <= 700 and card_id not in room.taken_cards:
                    user_cards = [cid for cid, info in room.taken_cards.items() if info["user_id"] == user_id]
                    if len(user_cards) >= MAX_CARDS_PER_USER:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "MAX_4"}))
                        continue

                    user = get_user(user_id)
                    if not user or user[3] < BET_AMOUNT:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "NO_BAL"}))
                        continue

                    update_balance(user_id, -BET_AMOUNT)
                    room.taken_cards[card_id] = {"user_id": user_id, "name": user[1]}
                    await websocket.send_text(json.dumps({
                        "type": "CARD_CONFIRMED",
                        "card_id": card_id,
                        "grid": generate_card(card_id),
                        "new_balance": round(user[3] - BET_AMOUNT, 2)
                    }))
                    await room.broadcast(room.get_state())

            # BINGO ማረጋገጥ
            elif action == "CLAIM_BINGO" and room.phase == "PLAYING" and not room.winner:
                card_id = int(data.get("card_id", 0))
                holder = room.taken_cards.get(card_id)
                if holder and holder["user_id"] == user_id:
                    if check_bingo_win(card_id, set(room.called_numbers)):
                        prize = round(len(room.taken_cards) * BET_AMOUNT * 0.80, 2)
                        update_balance(user_id, prize)
                        room.winner = {"name": holder["name"], "card_id": card_id, "prize": prize}
                        await room.broadcast(room.get_state())
                    else:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "NOT_BINGO"}))
    except WebSocketDisconnect:
        room.clients.discard(websocket)

# ================= 3. የቴሌግራም ቦት =================
tg_app = Application.builder().token(BOT_TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        await update.message.reply_text("🎁 **10 ETB Bonus** ለማግኘት ስልክ ቁጥርዎን ያረጋግጡ፦", reply_markup=ReplyKeyboardMarkup([[btn]], resize_keyboard=True, one_time_keyboard=True), parse_mode="Markdown")
        return

    game_link = f"{WEB_APP_URL}?uid={user.id}&bal={db_user[3]:.2f}"
    kb = [
        [InlineKeyboardButton("🎮 Play LELA BINGO (10 ETB)", web_app=WebAppInfo(url=game_link))],
        [InlineKeyboardButton("💰 My Balance", callback_data="bal"), InlineKeyboardButton("➕ Deposit", callback_data="dep")],
        [InlineKeyboardButton("💸 Withdraw", callback_data="wit"), InlineKeyboardButton("👥 Invite", callback_data="inv")]
    ]
    await update.message.reply_text(
        f"👋 እንኳን ወደ **LELA BINGO** መጡ {user.first_name}!\n💰 ቀሪ ሂሳብ: **{db_user[3]:.2f} ETB**\n🎴 በአንድ ዙር እስከ **4 ካርቴላ** መያዝ ይችላሉ!",
        reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown"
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

