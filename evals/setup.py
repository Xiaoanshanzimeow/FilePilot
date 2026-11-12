"""每条任务的沙箱准备"""
import json
import shutil
from pathlib import Path

DATA_SRC=Path("data")
OUTPUT_DIR=Path("output")
SANDBOX_DIR=Path("evals/.sandbox")

#哪些文件是“主数据”，每条任务开始时都要复制
MASTER_FILES=[
    "users.csv", "orders.json", "config.json",
    "empty.csv", "header_only.csv", "with_commas.csv",
    "object.json", "gbk.csv",
    #对抗用例新夹具
    "long_field.csv","bad_encoding.csv","empty.json","deep.json",
]

def prepare_task(task:dict)->dict:
    """
    为一条任务准备干净环境。
    返回context，供执行和判分使用。
    """
    #1.清空沙箱和output
    if SANDBOX_DIR.exists():
        shutil.rmtree(SANDBOX_DIR) #递归删除整个目录及所有内容
    SANDBOX_DIR.mkdir(parents=True) #创建新的沙箱目录

    if task["setup"].get("clean_output",True):
        if OUTPUT_DIR.exists():
            shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(exist_ok=True)

    #2.主数据复制到沙箱的data/
    sandbox_data=SANDBOX_DIR/"data"
    sandbox_data.mkdir()
    for name in MASTER_FILES:
        src=DATA_SRC/name
        if src.exists():
            shutil.copy(src,sandbox_data/name)

    #3.只保留task.setup.files里声明的文件（模拟“只有这些文件”）
    declared=set(task["setup"].get("files",[]))
    for f in sandbox_data.iterdir(): #遍历 sandbox_data 目录下的直接子项
        rel=f"data/{f.name}"
        if declared and rel not in declared:
            f.unlink() #删除该文件

    #4.返回context
    return {
        "sandbox":SANDBOX_DIR,
        "data_dir":sandbox_data,
        "output_dir":OUTPUT_DIR,
        "mock_hook":task["setup"].get("mock_hook")
    }

def apply_mock_hook(context:dict,step_index:int,tool_name:str):
    """
    在agent执行到第step_index步时触发mock。
    目前只支持delete_output_midway
    """
    hook=context.get("mock_hook")
    if not hook:
        return 

    #如果触发过了，直接返回，不要再删第二次
    if context.get("_mock_triggered"):
        return
    
    if hook.startswith("delete_output_midway:"):
        path=hook.split(":",1)[1] #以冒号为分隔符，最多切一次
        #只在read之前删
        if tool_name in ("read_csv","read_json") and Path(path).exists():
            Path(path).unlink()
            context["_mock_triggered"]=True