from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .io_utils import save_json, load_json


def hash_dict(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def cache_key(*, session_id: str, kind: str, params: dict, code_version: str = "aplus_v2") -> str:
    return hash_dict({"session_id": session_id, "kind": kind, "params": params, "code_version": code_version})


def write_cache_meta(path: str | Path, meta: dict) -> None:
    save_json(path, meta)


def read_cache_meta(path: str | Path) -> dict:
    return load_json(path)


def compatible(meta: dict, *, expected: dict) -> bool:
    for k, v in expected.items():
        if meta.get(k) != v:
            return False
    return True
