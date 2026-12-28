"""Daily DeepSeek usage caps for the public demo.

Ledger lives in a local SQLite file. On Streamlit Cloud the filesystem is
ephemeral, so counters reset when the app restarts/redeploys; pair this with
a small DeepSeek account balance as the hard backstop. No API key, question
text or visitor identity is stored here.
"""
from contextlib import closing
from datetime import datetime, time, timedelta
from pathlib import Path
import os
import sqlite3
from zoneinfo import ZoneInfo

TZ = ZoneInfo('Asia/Shanghai')
LEDGER = Path(os.getenv('KP_USAGE_LEDGER', Path(__file__).parent / 'work' / 'token_usage.sqlite3'))

class UsageBlocked(Exception):
    pass

def _env_int(name, default):
    try:
        return max(0, int(os.getenv(name, str(default))))
    except ValueError:
        return default

def daily_token_limit():
    return _env_int('DAILY_TOKEN_LIMIT', 200000)

def visitor_daily_limit():
    return _env_int('VISITOR_DAILY_LIMIT', 10)

def day_start(now):
    """Epoch of today's 00:00 Asia/Shanghai for epoch `now`."""
    local = datetime.fromtimestamp(now, TZ)
    return datetime.combine(local.date(), time.min, TZ).timestamp()

def _connect():
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(LEDGER, timeout=3)
    db.execute('CREATE TABLE IF NOT EXISTS token_ledger '
               '(id INTEGER PRIMARY KEY, started REAL, session TEXT, tokens INTEGER)')
    return db

def today_usage(now, session=None):
    """(tokens_used_today, token_limit, visitor_calls_today, visitor_limit)"""
    start = day_start(now)
    with closing(_connect()) as db:
        used = db.execute('SELECT COALESCE(SUM(tokens),0) FROM token_ledger WHERE started>=?',
                          (start,)).fetchone()[0]
        calls = 0
        if session:
            calls = db.execute('SELECT COUNT(*) FROM token_ledger WHERE started>=? AND session=?',
                               (start, session)).fetchone()[0]
    return int(used), daily_token_limit(), int(calls), visitor_daily_limit()

def check(session, now):
    """Raise UsageBlocked before an API call if a cap is already reached.

    session=None (developer/evaluation paths) skips the per-visitor cap.
    A limit of 0 disables that cap.
    """
    used, token_limit, calls, visitor_limit = today_usage(now, session)
    if token_limit and used >= token_limit:
        raise UsageBlocked('今日演示额度已用完，请明天再试。')
    if session and visitor_limit and calls >= visitor_limit:
        raise UsageBlocked(f'今日提问次数已达上限（{visitor_limit} 次），请明天再试。')

def record(session, tokens, now):
    tokens = max(0, int(tokens or 0))
    with closing(_connect()) as db, db:
        db.execute('INSERT INTO token_ledger(started,session,tokens) VALUES(?,?,?)',
                   (now, session, tokens))

def usage_total(usage):
    """Total tokens from a DeepSeek usage dict, or None if unavailable."""
    usage = usage or {}
    total = usage.get('total_tokens')
    if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
        return total
    parts = [usage.get('prompt_tokens'), usage.get('completion_tokens')]
    if all(isinstance(p, int) and not isinstance(p, bool) and p >= 0 for p in parts):
        return sum(parts)
    return None

def estimate_tokens(*texts):
    """Conservative fallback when the API returns no usage: ~1 token/char."""
    return sum(len(t or '') for t in texts)
