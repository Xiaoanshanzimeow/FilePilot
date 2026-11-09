import pytest
from filepilot.tools.readers import read_csv,read_json

#tmp_path是pytest内部写好的一个fixture，注入依赖，把名字写进测试函数参数就会前置调用，在临时目录下创建空文件夹并返回路径---生命周期：function

def test_read_csv_normal(tmp_path):
    """测试正常的csv文件"""
    file_path=tmp_path/"test.csv" 
    with open(file_path,"w",encoding="utf-8") as f:
        f.write("id,name\n1,小明\n2,小红")

    res=read_csv(str(file_path))

    assert res["ok"] is True
    assert len(res["data"])==2
    assert res["data"][0]["name"]=="小明"

def test_read_csv_file_not_found():
    """测试文件不存在"""
    res=read_csv("不存在的文件.csv")
    assert res["ok"] is False
    assert res["error"]["type"]=="file_not_found"

def test_read_csv_file_empty(tmp_path):
    """测试文件为空"""
    file_path=tmp_path/"empty.csv"
    with open(file_path,"w",encoding="utf-8") as f:
        f.write("")

    res=read_csv(str(file_path))

    assert res["ok"] is True
    assert res["data"]==[]

def test_read_csv_only_header(tmp_path):
    """测试文件只有表头"""
    file_path=tmp_path/"only_header.csv"
    with open(file_path,"w",encoding="utf-8") as f:
        f.write("id,name\n")

    res=read_csv(str(file_path))

    assert res["ok"] is True
    assert res["data"]==[]

def test_read_json_normal(tmp_path):
    file_path=tmp_path/"nomarl.json"
    with open(file_path,"w",encoding="utf-8") as f:
        f.write('{"name":"小明"}') #单字典，不是列表

    res=read_json(str(file_path))

    assert res["ok"] is True
    assert len(res["data"])==1
    assert res["data"]["name"]=="小明"

def test_read_json_format_error(tmp_path):  
    file_path=tmp_path/"error.json"
    with open(file_path,"w",encoding="utf-8") as f:
        f.write(r"{name:小明}") #不加引号

    res=read_json(str(file_path))

    assert res["ok"] is False
    assert res["error"]["type"]=="json_decode_error"