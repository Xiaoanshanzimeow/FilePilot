import pytest
from filepilot.tools.stats import group_stats

def test_group_stats_count():
    """测试计数模式"""
    rows = [
        {"region": "东", "val": 10},
        {"region": "西", "val": 20},
        {"region": "东", "val": 30},
    ]
    res = group_stats(rows, group_by="region", agg="count")
    assert res["ok"] is True
    assert len(res["data"]) == 2
    
    # 由于你加了排序，东应该在前面
    east = res["data"][0]
    assert east["region"] == "东"
    assert east["count"] == 2

def test_group_stats_sum():
    """测试求和模式"""
    rows = [
        {"region": "东", "val": 10.5},
        {"region": "东", "val": 20.5},
        {"region": "西", "val": "abc"}, # 脏数据，应该被跳过
        {"region": "西", "val": 50},
    ]
    res = group_stats(rows, group_by="region", agg="sum", value_field="val")
    assert res["ok"] is True
    east = [x for x in res["data"] if x["region"] == "东"][0]
    west = [x for x in res["data"] if x["region"] == "西"][0]
    
    assert east["sum"] == 31    # 10.5 + 20.5，且去掉了 .0
    assert west["sum"] == 50    # "abc" 被 try-except 跳过了

def test_group_stats_invalid_agg():
    """测试非法的聚合方式"""
    res = group_stats([], group_by="id", agg="max") # 不支持 max
    assert res["ok"] is False
    assert res["error"]["type"] == "invalid_agg"

def test_group_stats_sum_missing_field():
    """测试求和时没给 value_field"""
    res = group_stats([], group_by="id", agg="sum")
    assert res["ok"] is False
    assert res["error"]["type"] == "missing_param"