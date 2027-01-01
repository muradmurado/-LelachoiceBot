import os, json, random, asyncio
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from db import init_db, run_q
from bot_handlers import ADMIN_ID, get_user, get_bonus_rate, add_main_balance, add_win_balance, add_weekly_game, deduct_play_balance, refund_play_balance, start, handle_contact, button_handler, message_handler

BOT_TOKEN = os.getenv("BOT_TOKEN", "9252859600:AAFhZ7mI2fcHihAxN__vIuiptxArVEEVgQ8")
ALLOWED_BETS = [10, 20, 30, 50, 100]

def generate_card(cid: int):
    rng = random.Random(cid)
    cols = [rng.sample(range(r[0], r[1] + 1), 5) for r in [(1,15),(16,30),(31,45),(46,60),(61,75)]]
    g = [[cols[c][r] for c in range(5)] for r in range(5)]
    g[2][2] = 0
    return g

def get_patterns(cid: int):
    g = generate_card(cid)
    return [[g[i][c] for c in range(5)] for i in range(5)] + [[g[r][i] for r in range(5)] for i in range(5)] + [[g[i][i] for i in range(5)], [g[i][4-i] for i in range(5)], [g[0][0], g[0][4], g[4][0], g[4][4]]]
  class BingoRoom:
    def __init__(self, bet: int):
        self.bet, self.phase, self.timer, self.round_id, self.taken, self.called, self.pool, self.winners, self.clients = float(bet), "SELECTING", 30, random.randint(100000, 999999), {}, [], [], [], set()

    async def broadcast(self, d: dict):
        msg, dead = json.dumps(d), set()
        for ws in self.clients:
            try: await ws.send_text(msg)
            except Exception: dead.add(ws)
        self.clients -= dead

    def state(self):
        return {"type": "STATE", "round_id": self.round_id, "bet_amount": self.bet, "phase": self.phase, "timer": self.timer, "taken_cards": list(self.taken.keys()), "players_count": len(set(v["user_id"] for v in self.taken.values())), "cards_count": len(self.taken), "prize_pool": round(len(self.taken)*self.bet*0.8, 2), "called_numbers": self.called, "winners": self.winners}

    async def game_loop(self):
        while True:
            self.round_id += 1; self.phase, self.taken, self.called, self.winners = "SELECTING", {}, [], []
            for t in range(30, 0, -1): self.timer = t; await self.broadcast(self.state()); await asyncio.sleep(1)
            if not self.taken: continue
            for h in self.taken.values(): add_weekly_game(h["user_id"])
            self.phase, self.pool = "PLAYING", list(range(1, 76)); random.shuffle(self.pool); await self.broadcast(self.state())
            while self.pool and not self.winners:
                await asyncio.sleep(3); self.called.append(self.pool.pop()); cset = set(self.called) | {0}
                for cid, h in self.taken.items():
                    if any(all(n in cset for n in pat) for pat in get_patterns(cid)):
                        self.winners.append({"user_id": h["user_id"], "name": h["name"], "card_id": cid, "prize": 0.0})
                if self.winners:
                    share = round((len(self.taken)*self.bet*0.8)/len(self.winners), 2); w_cids = set()
                    for w in self.winners:
                        w["prize"] = share; add_win_balance(w["user_id"], share); w_cids.add(w["card_id"])
                        try: await tg_app.bot.send_message(chat_id=w["user_id"], text=f"🎉 እንኳን ደስ ያለዎት! በካርቴላ #{w['card_id']} ({int(self.bet)} ETB) አሸንፈው {share:.2f} ETB ወደ ዋና ሂሳብዎ (Withdrawable) ገብቷል!")
                        except Exception: pass
                    ref = round(self.bet*0.3, 2)
                    for cid, h in self.taken.items():
                        if cid not in w_cids and any(sum(1 for n in pat if n in cset) == len(pat) - 1 for pat in get_patterns(cid)):
                            add_main_balance(h["user_id"], ref)
                            try: await tg_app.bot.send_message(chat_id=h["user_id"], text=f"🎁 ካርቴላ #{cid} ለ 1 ቁጥር ብቻ ስለቀረዎት 30% ({ref:.2f} ETB) ወደ መጫወቻ ሂሳብዎ ተመላሽ ሆኗል!")
                            except Exception: pass
                await self.broadcast(self.state())
            await asyncio.sleep(7)
            rooms = {b: BingoRoom(b) for b in ALLOWED_BETS}
tg_app = Application.builder().token(BOT_TOKEN).build()
tg_app.add_handler(CommandHandler("start", start))
tg_app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
tg_app.add_handler(CallbackQueryHandler(button_handler))
tg_app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, message_handler))

async def bonus_announcer():
    sent_day = None
    while True:
        now = datetime.now(timezone(timedelta(hours=3)))
        if now.hour == 16 and now.minute == 0 and sent_day != now.date():
            msg = ""
            if now.weekday() == 4: msg = "🎉 እንኳን ደስ ያላችሁ! የጁምዓ ልዩ +50% ቦነስ አሁን ጀምሯል! (እስከ ምሽቱ 2:00 ሰዓት ድረስ ለሚያስገቡት ገንዘብ +50% ተጨማሪ ቦነስ ያገኛሉ!)"
            elif now.weekday() == 6: msg = "🔥 እንኳን ደስ ያላችሁ! የእሁድ ልዩ +100% ቦነስ አሁን ጀምሯል! (እስከ ምሽቱ 2:00 ሰዓት ድረስ ለሚያስገቡት ገንዘብ እጥፍ +100% ቦነስ ያገኛሉ!)"
            if msg:
                sent_day = now.date()
                for u in (run_q("SELECT user_id FROM users", (), fetchall=True) or []):
                    try: await tg_app.bot.send_message(chat_id=u[0], text=msg)
                    except Exception: pass
        await asyncio.sleep(25)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    for r in rooms.values(): asyncio.create_task(r.game_loop())
    asyncio.create_task(bonus_announcer())
    await tg_app.initialize(); await tg_app.start()
    await tg_app.updater.start_polling(allowed_updates=["message", "callback_query"], drop_pending_updates=True)
    yield
    await tg_app.updater.stop(); await tg_app.stop(); await tg_app.shutdown()

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
@app.get("/ping")
async def ping(): return {"status": "alive"}
@app.get("/")
async def serve_index(): return FileResponse("index.html")
@app.get("/bingo_voices/{fname}")
async def serve_sound(fname: str):
    p = os.path.join("bingo_voices", fname)
    return FileResponse(p, media_type="audio/mpeg") if os.path.exists(p) else {"error": "not found"}
    @app.get("/api/leaderboard/{uid}")
async def api_lb(uid: int):
    rows = run_q("SELECT user_id, first_name, COALESCE(weekly_games,0) as wg FROM users ORDER BY wg DESC LIMIT 10", (), fetchall=True) or []
    u = get_user(uid); prizes = [3000, 2000, 1000] + [500]*7
    top = [{"rank": i+1, "user_id": r[0], "name": r[1] or "Player", "games": r[2], "prize": prizes[i]} for i, r in enumerate(rows)]
    return {"top": top, "me": {"name": u[1] if u else "You", "games": (u[7] or 0) if u else 0}}

@app.get("/api/wallet/{uid}")
async def api_wallet(uid: int):
    u = get_user(uid); rate, btxt = get_bonus_rate()
    txs = run_q("SELECT tx_type, amount, method, status, created_at FROM tx_history WHERE user_id=? ORDER BY id DESC LIMIT 10", (uid,), fetchall=True) or []
    return {"name": u[1] if u else "Player", "phone": u[2] if u else "-", "referrals": u[6] if u else 0, "main_balance": round(u[3], 2) if u else 0.0, "win_balance": round(u[4], 2) if u else 0.0, "bonus_rate": int(rate*100), "bonus_label": btxt, "history": [{"type": t[0], "amount": t[1], "method": t[2], "status": t[3], "date": t[4]} for t in txs]}

@app.post("/api/deposit")
async def api_deposit(req: Request):
    d = await req.json(); uid, amt, method, ref = int(d["user_id"]), float(d["amount"]), d["method"], d["ref"]; u = get_user(uid)
    if not u or amt < 10: return {"ok": False, "msg": "ቢያንስ 10 ETB ያስገቡ!"}
    rate, btxt = get_bonus_rate(); tot = round(amt * (1.0 + rate), 2)
    run_q("INSERT INTO tx_history (user_id, tx_type, amount, method, status, created_at) VALUES (?, 'DEPOSIT', ?, ?, 'PENDING', ?)", (uid, tot, method, datetime.now().strftime("%m/%d/%Y")))
    kb = [[InlineKeyboardButton(f"✅ Approve (+{int(tot)} ETB)", callback_data=f"adm_dep_{uid}_{tot}"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{uid}")]]
    await tg_app.bot.send_message(chat_id=ADMIN_ID, text=f"📥 Web Deposit | {u[1]} ({uid})\n🏦 {method} | 💵 {amt} ETB ({btxt or '0% Bonus'} -> {tot} ETB)\n🧾 Ref: {ref}", reply_markup=InlineKeyboardMarkup(kb))
    return {"ok": True, "msg": f"ጥያቄዎ ({tot} ETB ከቦነስ ጋር) ለአድሚን ተልኳል!"}

@app.post("/api/withdraw")
async def api_withdraw(req: Request):
    d = await req.json(); uid, amt, method, acc = int(d["user_id"]), float(d["amount"]), d["method"], d["account"]; u = get_user(uid)
    if not u or amt < 50 or amt > u[4]: return {"ok": False, "msg": "በቂ ዋና ሂሳብ (ቢያንስ 50 ETB) የለዎትም!"}
    run_q("INSERT INTO tx_history (user_id, tx_type, amount, method, status, created_at) VALUES (?, 'WITHDRAW', ?, ?, 'PENDING', ?)", (uid, amt, method, datetime.now().strftime("%m/%d/%Y")))
    kb = [[InlineKeyboardButton(f"✅ Paid ({int(amt)} ETB)", callback_data=f"adm_wit_{uid}_{amt}"), InlineKeyboardButton("❌ Reject", callback_data=f"adm_rej_{uid}")]]
    await tg_app.bot.send_message(chat_id=ADMIN_ID, text=f"📤 Web Withdraw | {u[1]} ({uid})\n🏦 {method}: {acc}\n💵 መጠን: {amt} ETB", reply_markup=InlineKeyboardMarkup(kb))
    return {"ok": True, "msg": "የወጪ ጥያቄዎ ተልኳል!"}

@app.websocket("/ws/{bet}")
async def ws_ep(ws: WebSocket, bet: int):
    if bet not in rooms: return await ws.close()
    rm = rooms[bet]; await ws.accept(); rm.clients.add(ws); await ws.send_text(json.dumps(rm.state()))
    try:
        while True:
            d = json.loads(await ws.receive_text()); act, uid = d.get("action"), int(d.get("user_id", 0))
            if act == "GET_USER": u = get_user(uid); await ws.send_text(json.dumps({"type": "USER_INFO", "balance": round(u[3]+u[4], 2) if u else 0.0}))
            elif act == "SELECT_CARD" and rm.phase == "SELECTING":
                cid = int(d.get("card_id", 0))
                if 1 <= cid <= 700:
                    if cid in rm.taken and rm.taken[cid]["user_id"] == uid:
                        del rm.taken[cid]; nb = refund_play_balance(uid, rm.bet); await ws.send_text(json.dumps({"type": "CARD_REMOVED", "card_id": cid, "new_balance": nb})); await rm.broadcast(rm.state())
                    elif cid not in rm.taken:
                        if len([c for c, i in rm.taken.items() if i["user_id"] == uid]) >= 4: await ws.send_text(json.dumps({"type": "ERROR", "code": "MAX_4"})); continue
                        u = get_user(uid)
                        if not u or (u[3]+u[4]) < rm.bet: await ws.send_text(json.dumps({"type": "ERROR", "code": "NO_BAL"})); continue
                        nb = deduct_play_balance(uid, rm.bet); rm.taken[cid] = {"user_id": uid, "name": u[1]}; await ws.send_text(json.dumps({"type": "CARD_CONFIRMED", "card_id": cid, "grid": generate_card(cid), "new_balance": nb})); await rm.broadcast(rm.state())
            elif act == "CLAIM_BINGO" and rm.phase == "PLAYING":
                cid = int(d.get("card_id", 0)); h = rm.taken.get(cid)
                if h and h["user_id"] == uid and not any(w["card_id"] == cid for w in rm.winners):
                    cset = set(rm.called) | {0}
                    if any(all(n in cset for n in pat) for pat in get_patterns(cid)):
                        est = round((len(rm.taken)*rm.bet*0.8)/(len(rm.winners)+1), 2); rm.winners.append({"user_id": uid, "name": h["name"], "card_id": cid, "prize": est}); await rm.broadcast(rm.state())
                    else: await ws.send_text(json.dumps({"type": "ERROR", "code": "NOT_BINGO"}))
    except WebSocketDisconnect: rm.clients.discard(ws)
    
