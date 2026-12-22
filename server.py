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
from bot_handlers import get_user, update_balance, start, handle_contact, button_handler, message_handler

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
            invited_by INTEGER,
            referrals INTEGER DEFAULT 0
        )
    ''')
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
        if all(grid[i][c] in called_set for c in range(5)) or all(grid[r][i] in called_set for r in range(5)):
            return True
    return all(grid[i][i] in called_set for i in range(5)) or all(grid[i][4 - i] in called_set for i in range(5))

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

            # አሸናፊ ከተገኘ ተጨማሪ አሸናፊዎች ካሉ 2 ሰከንድ ጠብቆ ሽልማቱን በእኩል አካፍሎ ይከፍላል
            if self.winners:
                await asyncio.sleep(2)
                total_prize = len(self.taken_cards) * self.bet_amount * 0.80
                share = round(total_prize / len(self.winners), 2)
                for w in self.winners:
                    w["prize"] = share
                    update_balance(w["user_id"], share)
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
                await websocket.send_text(json.dumps({"type": "USER_INFO", "balance": round(user[3], 2) if user else 0.0}))

            elif action == "SELECT_CARD" and room.phase == "SELECTING":
                card_id = int(data.get("card_id", 0))
                if 1 <= card_id <= 700 and card_id not in room.taken_cards:
                    if len([c for c, info in room.taken_cards.items() if info["user_id"] == user_id]) >= MAX_CARDS_PER_USER:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "MAX_4"}))
                        continue
                    user = get_user(user_id)
                    if not user or user[3] < room.bet_amount:
                        await websocket.send_text(json.dumps({"type": "ERROR", "code": "NO_BAL"}))
                        continue
                    update_balance(user_id, -room.bet_amount)
                    room.taken_cards[card_id] = {"user_id": user_id, "name": user[1]}
                    await websocket.send_text(json.dumps({"type": "CARD_CONFIRMED", "card_id": card_id, "grid": generate_card(card_id), "new_balance": round(user[3] - room.bet_amount, 2)}))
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
        
