"""LLM query rewriting for colloquial questions.

Users ask colloquially ("卖瘦身胶囊会不会被封号") while rule books use
formal terms ("违禁药物、处方药物"); exact-match BM25 misses the clause
(colloquial set Recall@5 0.413 vs 0.973 on formal questions, 2026-12-29).
Rewriting the question into formal rule-book keywords and interleaving the
two BM25 rankings lifted colloquial Recall@5 to 0.66 (0.806 on a fresh
blind colloquial set) without regressing the formal dev set (0.970/0.973).

Failure is silent: no key, timeout, quota or API error returns "" and the
caller falls back to plain BM25.
"""
import os
import time

import requests

PROMPT = """你是平台社区规则检索的查询改写器。用户用口语问某个行为在小红书/抖音是否违规。
把问题改写成平台规则条文里可能出现的正式术语关键词, 帮助关键词检索命中对应条文。
要求: 输出 6-12 个关键词或短语, 空格分隔, 只输出关键词本身, 不要解释, 不要标点编号。
覆盖: 行为的正式名称、上位类别、相关处罚或处理方式。不要编造具体平台名之外的信息。
问题: {q}"""

_cache = {}


def rewrite_query(question):
    """Return formal-term keywords for `question`, or "" on any failure."""
    question = (question or "").strip()
    if not question:
        return ""
    if question in _cache:
        return _cache[question]
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not key or any(not 33 <= ord(c) <= 126 for c in key):
        return ""
    try:
        import usage_limit

        usage_limit.check(None, time.time())
        resp = requests.post(
            "https://api.deepseek.com/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
                "temperature": 0,
                "max_tokens": 120,
                "messages": [{"role": "user", "content": PROMPT.format(q=question)}],
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        tokens = usage_limit.usage_total(data.get("usage")) or usage_limit.estimate_tokens(question, text)
        usage_limit.record(None, tokens, time.time())
    except Exception:
        return ""
    # Keywords only: cap length so a runaway reply cannot flood the query.
    text = " ".join(text.split())[:200]
    _cache[question] = text
    return text


def interleave(first, second):
    """Merge two ranked (id, score) lists alternating, deduped, order kept."""
    seen, merged = set(), []
    for pair in zip(first, second):
        for identity, _score in pair:
            if identity not in seen:
                seen.add(identity)
                merged.append(identity)
    for identity, _score in list(first) + list(second):
        if identity not in seen:
            seen.add(identity)
            merged.append(identity)
    return merged
