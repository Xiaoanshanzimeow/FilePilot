import os
import pytest
from filepilot.tools.writers import write_file
import filepilot.tools.writers as writers

@pytest.fixture(autouse=True)
def mock_output_dir(tmp_path, monkeypatch):
    """
    这是一个 Pytest 的 Fixture 魔法。
    在每个测试运行前，把 writers 模块里的 OUTPUT_DIR 强行改成 tmp_path（临时沙盒）。
    这样测试生成的垃圾文件就不会污染真实的 output/ 目录。
    """
    monkeypatch.setattr(writers, "OUTPUT_DIR", str(tmp_path))

def test_write_json(tmp_path):
    """测试正常写入 JSON，并验证自动建目录"""
    data = [{"name": "小明", "age": 18}]
    # 故意带子目录，测试 os.makedirs 是否生效
    res = write_file("sub_dir/test.json", data)
    
    assert res["ok"] is True
    assert res["metrics"]["record_count"] == 1
    
    # 验证文件真的被写入到了 tmp_path
    target_file = tmp_path / "sub_dir" / "test.json"
    assert target_file.exists()

def test_write_csv(tmp_path):
    """测试正常写入 CSV"""
    data = [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]
    res = write_file("test.csv", data)
    
    assert res["ok"] is True
    target_file = tmp_path / "test.csv"
    assert target_file.exists()
    
    # 简单验证一下第一行是表头
    content = target_file.read_text(encoding="utf-8-sig")
    assert "id,name" in content

def test_write_empty_csv(tmp_path):
    """测试写入空列表到 CSV"""
    res = write_file("empty.csv", [])
    assert res["ok"] is True
    assert (tmp_path / "empty.csv").exists()

def test_write_security_traversal():
    """🚨 测试路径穿越越狱（被强制拦截）"""
    # 尝试用 ../ 爬出 output 目录
    res = write_file("../../etc/passwd.csv", "hack data")
    assert res["ok"] is False
    assert res["error"]["type"] == "security_error"

def test_write_security_absolute(tmp_path):
    """ 测试绝对路径（被安全降级为相对路径并关进沙箱）"""
    # 传入系统绝对路径，并给一个合法的列表数据
    res = write_file("/etc/passwd.csv", [{"hack": "data"}])
    
    # 应该成功，因为你的 lstrip 把开头的 / 砍掉了，变成了安全的相对路径
    assert res["ok"] is True
    
    # 验证它最终写到了 tmp_path/etc/passwd.csv，绝对没有碰真正的系统文件
    target_file = tmp_path / "etc" / "passwd.csv"
    assert target_file.exists()

def test_write_invalid_format():
    """测试无法推断格式"""
    res = write_file("data.txt", [{"a": 1}])
    assert res["ok"] is False
    assert res["error"]["type"] == "invalid_format"

def test_write_csv_invalid_data():
    """测试给 CSV 传错数据格式（比如传了字符串）"""
    res = write_file("bad.csv", "not a list")
    assert res["ok"] is False
    assert res["error"]["type"] == "invalid_data"

def test_write_empty_filename():
    """测试非法文件名"""
    # 传 "." 或者 ".." 才会触发你的 invalid_filename
    res = write_file(".", "data")
    assert res["ok"] is False
    assert res["error"]["type"] == "invalid_filename"