import os, json, random, asyncio, sqlite3
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from bot_handlers import get_user, add_main_balance, add_win_balance, deduct_play_balance, refund_play_balance, start, handle_contact, button_handler, message_handler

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

def get_patterns(cid: int):
    g = generate_card(cid)
    rows = [[g[i][c] for c in range(5)] for i in range(5)]
    cols = [[g[r][i] for r in range(5)] for i in range(5)]
    diags = [[g[i][i] for i in range(5)], [g[i][4-i] for i in range(5)]]
    corners = [[g[0][0], g[0][4], g[4][0], g[4][4]]]
    return rows + cols + diags + corners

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
                self.called.append(self.pool.pop())
                cset = set(self.called) | {0}
                for cid, h in self.taken.items():
                    if any(all(n in cset for n in pat) for pat in get_patterns(cid)):
                        self.winners.append({"user_id": h["user_id"], "name": h["name"], "card_id": cid, "prize": 0.0})
                if self.winners:
                    share = round((len(self.taken)*self.bet*0.8)/len(self.winners), 2)
                    w_cids = set()
                    for w in self.winners:
                        w["prize"] = share; add_win_balance(w["user_id"], share); w_cids.add(w["card_id"])
                        try: await tg_app.bot.send_message(chat_id=w["user_id"], text=f"🎉 እንኳን ደስ ያለዎት! በካርቴላ #{w['card_id']} ({int(self.bet)} ETB መደብ) አሸንፈው {share:.2f} ETB ወደ Withdrawable ሂሳብዎ ገብቷል!")
                        except Exception: pass
                    ref = round(self.bet*0.3, 2)
                    for cid, h in self.taken.items():
                        if cid not in w_cids and any(sum(1 for n in pat if n in cset) == len(pat) - 1 for pat in get_patterns(cid)):
                            add_main_balance(h["user_id"], ref)
                            try: await tg_app.bot.send_message(chat_id=h["user_id"], text=f"🎁 ካርቴላ #{cid} ለ 1 ቁጥር ብቻ ስለቀረዎት 30% ({ref:.2f} ETB) ወደ Main Balance ተመላሽ ሆኖልዎታል!")
                            except Exception: pass
                await self.broadcast(self.state())
            await asyncio.sleep(7)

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
    await tg_app.initialize(); await tg_app.start()
    await tg_app.updater.start_polling(allowed_updates=["message", "callback_query"])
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
                if 1 <= cid <= 700:
                    if cid in rm.taken and rm.taken[cid]["user_id"] == uid:
                        del rm.taken[cid]
                        nb = refund_play_balance(uid, rm.bet)
                        await ws.send_text(json.dumps({"type": "CARD_REMOVED", "card_id": cid, "new_balance": nb}))
                        await rm.broadcast(rm.state())
                    elif cid not in rm.taken:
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
                    if any(all(n in cset for n in pat) for pat in get_patterns(cid)):
                        est = round((len(rm.taken)*rm.bet*0.8)/(len(rm.winners)+1), 2)
                        rm.winners.append({"user_id": uid, "name": h["name"], "card_id": cid, "prize": est})
                        await rm.broadcast(rm.state())
                    else: await ws.send_text(json.dumps({"type": "ERROR", "code": "NOT_BINGO"}))
    except WebSocketDisconnect: rm.clients.discard(ws)
    
