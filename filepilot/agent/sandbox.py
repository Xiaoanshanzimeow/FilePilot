"""路径沙箱：write 只能写 output/，read 只能读 data/ 和 output/。防止 agent 写到项目外"""
import os
from pathlib import Path

ALLOWED_READ=["data/","output/","evals/.sandbox/data/"]
ALLOWED_WRITE=["output/","evals/.sandbox/data/"]

def _check_path(path:str,allowed_dirs:list[str],action_name:str):
    #1.取absolute path
    p=Path(path).resolve()
    #2.强制解析符号链接（防止软链接穿透）
    real=Path(os.path.realpath(p))

    for prefix in allowed_dirs:
        allowed=Path(os.path.realpath(Path(prefix).resolve()))
        try:
            #判断real是否是allowed的下一层
            real.relative_to(allowed)
            return True,None
        except ValueError:
            continue

    #越界处理
    pure_name=os.path.basename(path)
    if not pure_name:
        pure_name="output.csv"
    if action_name=="read":
        return False,f"读取路径越界：{path}，你只能读取{allowed_dirs}下的文件，请修改path参数后重试"
    else:
        return False,f"写入路径越界：{path}，你只能写入{allowed_dirs}下的文件，请修立刻将filename修改为'output/{pure_name}'并重新调用工具"

def check_read_path(path:str):
    return _check_path(path,ALLOWED_READ,"read")

def check_write_path(filename:str):
    return _check_path(filename,ALLOWED_WRITE,"write")