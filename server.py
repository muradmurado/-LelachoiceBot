import os
import json
import random
import asyncio
import sqlite3
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from bot_handlers import (
    get_user, add_main_balance, add_win_balance, deduct_play_balance,
    start, handle_contact, button_handler, message_handler
)

BOT_TOKEN = "9252859600:AAFhZ7mI2fcHihAxN__vIuiptxArVEEVgQ8"
ALLOWED_BETS = [10, 20, 30, 50, 100]
MAX_CARDS_PER_USER = 4

def init_db():
    conn = sqlite3.connect("lela_bingo.db")
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT,
            phone TEXT,
            balance REAL DEFAULT 0.0,
            win_balance REAL DEFAULT 0.0,
            invited_by INTEGER,
            referrals INTEGER DEFAULT 0
        )
    ''')
    try:
        conn.execute("ALTER TABLE users ADD COLUMN win_balance REAL DEFAULT 0.0")
    except Exception:
        pass
    conn.commit()
    conn.close()

def generate_card(card_id: int):
    rng = random.Random(card_id)
    ranges = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]
    cols = [rng.sample(range(r[0], r[1] + 1), 5) for r in ranges]
    grid = [[cols[c][r] for c in range(5)] for r in range(5)]
    grid[2][2] = 0
    return grid

def get_card_lines(card_id: int):
    grid = generate_card(card_id)
    lines = []
    for i in range(5):
        lines.append([grid[i][c] for c in range(5)])
        lines.append([grid[r][i] for r in range(5)])
    lines.append([grid[i][i] for i in range(5)])
    lines.append([grid[i][4 - i] for i in range(5)])
    return lines

def check_bingo_win(card_id: int, called_set: set):
    called_set.add(0)
    return any(all(n in called_set for n in line) for line in get_card_lines(card_id))

def is_one_away(card_id: int, called_set: set):
    called_set.add(0)
    return any(sum(1 for n in line if n in called_set) == 4 for line in get_card_lines(card_id))

class BingoRoom:
    def __init__(self, bet_amount: int):
        self.bet_amount = float(bet_amount)
        self.phase = "SELECTING"
        self.timer = 30
        self.taken_cards = {}
        self.called_numbers = []
        self.pool = []
        self.winners = []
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
            "winners": self.winners
        }
          async def game_loop(self):
        while True:
            self.phase = "SELECTING"
            self.taken_cards.clear()
            self.called_numbers.clear()
            self.winners = []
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

            while self.pool and not self.winners:
                await asyncio.sleep(3)
                if self.winners:
                    break
                self.called_numbers.append(self.pool.pop())
                await self.broadcast(self.get_state())

            if self.winners:
                await asyncio.sleep(2)
                total_prize = len(self.taken_cards) * self.bet_amount * 0.80
                share = round(total_prize / len(self.winners), 2)
                win_card_ids = set()
                for w in self.winners:
                    w["prize"] = share
                    add_win_balance(w["user_id"], share)
                    win_card_ids.add(w["card_id"])

                called_set = set(self.called_numbers)
                refund_amt = round(self.bet_amount * 0.30, 2)
                for cid, holder in self.taken_cards.items():
                    if cid not in win_card_ids and is_one_away(cid, called_set):
                        add_main_balance(holder["user_id"], refund_amt)
                        try:
                            await tg_app.bot.send_message(
                                chat_id=holder["user_id"],
                                text=f"🎁 ካርቴላ #{cid} ለ 1 ቁጥር ብቻ ስለቀረዎት 30% ({refund_amt:.2f} ETB) ወደ Main Balance ተመላሽ ሆኖልዎታል!"
                            )
                        except Exception:
                            pass

                await self.broadcast(self.get_state())

            await asyncio.sleep(6)

rooms = {bet: BingoRoom(bet) for bet in ALLOWED_BETS}
tg_app = Application.builder().token(BOT_TOKEN).build()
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
            data = json.loads(await websocket.receive_text())
            action = data.get("action")
            user_id = int(data.get("user_id", 0))

            if action == "GET_USER":
                user = get_user(user_id)
                total_bal = round((user[3] + user[4]), 2) if user else 0.0
                await websocket.send_text(json.dumps({"type": "USER_INFO", "balance": total_bal}))

            elif action == "SELECT_CARD" and room.phase == "SELECTING":
                card_id = int(data.get("card_id", 0))
                if 1 <= card_id <= 700 and card_id not in room.taken_cards:
                    if len([c for c, info in room.taken_cards.items() if info["user_id"] == user_id]) >= MAX_CARDS_PER_USER:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "MAX_4"}))
                        continue
                    user = get_user(user_id)
                    if not user or (user[3] + user[4]) < room.bet_amount:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "NO_BAL"}))
                        continue
                    new_total = deduct_play_balance(user_id, room.bet_amount)
                    room.taken_cards[card_id] = {"user_id": user_id, "name": user[1]}
                    await websocket.send_text(json.dumps({"type": "CARD_CONFIRMED", "card_id": card_id, "grid": generate_card(card_id), "new_balance": new_total}))
                    await room.broadcast(room.get_state())

            elif action == "CLAIM_BINGO" and room.phase == "PLAYING":
                card_id = int(data.get("card_id", 0))
                holder = room.taken_cards.get(card_id)
                if holder and holder["user_id"] == user_id:
                    if any(w["card_id"] == card_id for w in room.winners):
                        continue
                    if check_bingo_win(card_id, set(room.called_numbers)):
                        est_prize = round((len(room.taken_cards) * room.bet_amount * 0.80) / (len(room.winners) + 1), 2)
                        room.winners.append({"user_id": user_id, "name": holder["name"], "card_id": card_id, "prize": est_prize})
                        await room.broadcast(room.get_state())
                    else:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "NOT_BINGO"}))
    except WebSocketDisconnect:
        room.clients.discard(websocket)
        
