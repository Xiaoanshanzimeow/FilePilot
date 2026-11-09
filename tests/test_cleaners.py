import pytest
from filepilot.tools.cleaners import clean

def test_clean_normal():
    """测试正常数据，无任何过滤"""
    rows = [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]
    res = clean(rows)
    assert res["ok"] is True
    assert len(res["data"]) == 2

def test_clean_invalid_input():
    """测试输入非列表（防御性校验）"""
    res = clean({"id": 1})  # 传个字典而不是列表
    assert res["ok"] is False
    assert res["error"]["type"] == "invalid_input"

def test_clean_missing_field():
    """测试缺少必填字段，应该直接报错"""
    rows = [{"id": 1, "name": "A"}, {"id": 2}]  # 第二行缺 name
    res = clean(rows, required_fields=["id", "name"])
    assert res["ok"] is False
    assert res["error"]["type"] == "missing_field"

def test_clean_drop_missing():
    """测试丢弃包含空值的行"""
    rows = [
        {"id": 1, "name": "A"},
        {"id": 2, "name": ""},   # 空字符串
        {"id": 3, "name": None}  # None
    ]
    res = clean(rows, required_fields=["id", "name"], drop_missing=True)
    assert res["ok"] is True
    assert len(res["data"]) == 1
    assert res["metrics"]["missing_removed"] == 2

def test_clean_dedupe():
    """测试去重功能"""
    rows = [
        {"id": 1, "name": "A"},
        {"id": 1, "name": "A-dup"},
        {"id": 2, "name": "B"}
    ]
    res = clean(rows, dedupe_by="id")
    assert res["ok"] is True
    assert len(res["data"]) == 2
    assert res["metrics"]["duplicates_removed"] == 1