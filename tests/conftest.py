# -*- coding: utf-8 -*-
"""SR06 测试公共夹具：把后端加入 sys.path，并指向临时库。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture()
def lab(tmp_path, monkeypatch):
    import db

    monkeypatch.setenv("SILKREEL_DATA", str(tmp_path))
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "silkreel.sqlite3")
    from seed import seed_data

    seed_data()
    return db
