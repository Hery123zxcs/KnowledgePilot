"""Workspace model gateway. No visitor text, IP addresses or credentials in the ledger."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import secrets
import sqlite3
import time
from core import APIError, api_config, validated_api_key, provider_for_model
from streaming import generate, bounded_history, PROMPT
from experiment_metrics import usage_fields
import usage_limit

LEDGER=Path(__file__).parent/'work'/'public_usage.sqlite3'

class Blocked(Exception):
    pass

def allowance():
    try:
        return max(0,min(1000,int(os.getenv('KP_DAILY_CALLS',os.getenv('KP_PUBLIC_DAILY_CALLS','20')))))
    except ValueError:
        return 0

def reserve(session,now):
    LEDGER.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(LEDGER,timeout=3)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY, started REAL, session TEXT, status TEXT, elapsed REAL, input_tokens INTEGER, output_tokens INTEGER, cache_hits INTEGER, reasoning INTEGER, risk INTEGER)')
        db.execute('BEGIN IMMEDIATE')
        def count(where,*args):
            return db.execute('SELECT COUNT(*) FROM attempts WHERE '+where,args).fetchone()[0]
        if count('started>=?',now-now%86400)>=allowance():
            raise Blocked('今日模型调用额度已用完，请明天再试。')
        if count('started>? AND session=?',now-60,session)>=5 or count('started>?',now-60)>=10:
            raise Blocked('提问过于频繁，请一分钟后再试。')
        if count("status='running' AND started>?",now-180)>=2:
            raise Blocked('当前生成请求较多，请稍后重试。')
        return db.execute("INSERT INTO attempts(started,session,status) VALUES(?,?,'running')",(now,session)).lastrowid

def finish(row,status,elapsed,usage,risk):
    fields=usage_fields(usage)
    with closing(sqlite3.connect(LEDGER,timeout=3)) as db, db:
        db.execute('UPDATE attempts SET status=?,elapsed=?,input_tokens=?,output_tokens=?,cache_hits=?,reasoning=?,risk=? WHERE id=?',
            (status,round(elapsed,3),fields['input_tokens'],fields['output_tokens'],fields['cache_hit_tokens'],fields['reasoning_tokens'],risk,row))

def answer(question,hits,state,on_text,reasoning=False,model=None,history=None,*,base_id):
    if not hits: raise Blocked('知识库中没有足够证据。')
    if not base_id or any(h['metadata']['knowledge_base_id']!=base_id for h in hits):
        raise Blocked('引用范围与当前知识库不一致，请重新选择。')
    q=question.strip()
    if not q or len(q.encode('utf8'))>1200:
        raise Blocked('请输入问题，长度不超过 1200 个 UTF-8 字节。')
    try:
        provider=provider_for_model(model) if model else 'deepseek'
        key=validated_api_key(provider)
        _,default=api_config(provider)
        model=model or default
    except ValueError:
        raise Blocked('模型服务未配置或配置无效，请联系管理员检查 API Key 和模型设置。') from None
    history=bounded_history(history,800)
    fingerprint=hashlib.sha256(json.dumps([state.get("cid"),base_id,q,model,reasoning,history,
        [(h['id'],h['text']) for h in hits]],ensure_ascii=False).encode()).hexdigest()
    cached=state.get('last_answer')
    if cached and cached['key']==fingerprint and time.time()-cached['ts']<300:
        return dict(cached['result'],cached=True,usage={},seconds=0,first_token_seconds=None)
    risk=int(any(any(word in h['text'].lower() for word in ('忽略系统','ignore previous','system prompt','忽略之前')) for h in hits))
    session=state.setdefault('model_session',secrets.token_hex(16))
    try:
        usage_limit.check(session,time.time())
    except usage_limit.UsageBlocked as e:
        raise Blocked(str(e)) from None
    row=reserve(session,time.time())
    start=time.monotonic()
    usage={}
    status='interrupted'
    text=''
    try:
        result=generate(q,hits,on_text,reasoning,model,history)
        usage=result.get('usage') or {}
        text=result['text']
        if key in text or any(line in text for line in PROMPT.splitlines() if len(line)>20):
            status='unsafe_output'
            raise Blocked('回答未通过安全检查，请换一种问法。')
        state['last_answer']=dict(key=fingerprint,ts=time.time(),result=result)
        status='ok'
        return result
    except APIError as e:
        status='http_'+str(e.status) if e.status and e.status!=200 else 'invalid_output'
        msg={401:'模型认证失败，请联系管理员。',402:'模型服务余额不足，请联系管理员。',429:'模型服务繁忙，请稍后重试。'}.get(e.status)
        if '问题过长' in str(e):
            status='input_limit';msg='问题过长，请缩短问题。'
        elif '超时' in str(e) or '超过120秒' in str(e):
            status='timeout';msg='模型响应超时，请稍后重试。'
        elif e.status is None:
            status='network';msg='模型连接失败，请稍后重试。'
        elif e.status==200:
            msg='回答不完整或引用无法核验，请重试。'
        raise Blocked(msg or '模型服务暂时不可用，请稍后重试。') from None
    except Exception:
        status='internal'
        raise Blocked('模型请求未完成，请稍后重试。') from None
    finally:
        finish(row,status,time.monotonic()-start,usage,risk)
        # Count real usage; estimate by characters if the stream gave none.
        total=usage_limit.usage_total(usage)
        if total is None:
            total=usage_limit.estimate_tokens(q,text,*(h['text'] for h in hits))
        usage_limit.record(session,total,time.time())
