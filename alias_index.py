"""Colloquial alias index for the seeded platform-rule chunks.

Offline doc expansion: each rule chunk carries pre-generated everyday
phrasings of the behaviors it covers (alias_index.json, keyed by chunk
content hash), so a colloquial question can match colloquial wording
instead of formal clause terms. Only exact seeded rule chunks have
aliases; user-uploaded documents are unaffected. Missing/corrupt index
degrades to no aliases, never an error.
"""
import hashlib
import json
from pathlib import Path

_INDEX = None


def _load():
    global _INDEX
    if _INDEX is None:
        try:
            path = Path(__file__).resolve().parent / "alias_index.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            _INDEX = data if isinstance(data, dict) else {}
        except Exception:
            _INDEX = {}
    return _INDEX


def alias_for(text):
    """Return colloquial alias phrases for an exact rule chunk, or ""."""
    if not text:
        return ""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    alias = _load().get(digest, "")
    return alias if isinstance(alias, str) else ""


def has_aliases(texts):
    return any(alias_for(t) for t in texts)
