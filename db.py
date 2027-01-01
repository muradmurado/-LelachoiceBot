import os, sqlite3

DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

def get_conn():
    if DATABASE_URL:
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    return sqlite3.connect("lela_bingo.db")

def run_q(sql, params=(), fetch=False, fetchall=False):
    conn = get_conn()
    cur = conn.cursor()
    if DATABASE_URL:
        sql = sql.replace("?", "%s")
    cur.execute(sql, params)
    res = cur.fetchall() if fetchall else (cur.fetchone() if fetch else None)
    conn.commit()
    cur.close()
    conn.close()
    return res

def init_db():
    run_q("CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, first_name TEXT, phone TEXT, balance REAL DEFAULT 0.0, win_balance REAL DEFAULT 0.0, invited_by BIGINT, referrals INTEGER DEFAULT 0, weekly_games INTEGER DEFAULT 0)")
    try:
        run_q("ALTER TABLE users ADD COLUMN weekly_games INTEGER DEFAULT 0")
    except Exception:
        pass
    run_q("CREATE TABLE IF NOT EXISTS bonus_claims (user_id BIGINT PRIMARY KEY, phone TEXT)")
    run_q("CREATE TABLE IF NOT EXISTS tx_history (id SERIAL PRIMARY KEY, user_id BIGINT, tx_type TEXT, amount REAL, method TEXT, status TEXT, created_at TEXT)" if DATABASE_URL else "CREATE TABLE IF NOT EXISTS tx_history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, tx_type TEXT, amount REAL, method TEXT, status TEXT, created_at TEXT)")
  
