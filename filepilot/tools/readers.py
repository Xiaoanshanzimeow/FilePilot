"""给大模型准备高质量的格式数据"""
import csv
import json
import time
import os
from filepilot.tools.contracts import success,failure

def read_csv(path:str, encoding: str = "utf-8-sig"):
    start_time=time.time()
    #文件是否存在
    if not os.path.exists(path):
        return failure("file_not_found",f"文件不存在：{path}")
    #文件是否完全为空
    if os.path.getsize(path)==0:
        return failure("empty_file","文件完全为空")
    try:
        with open(path,"r",encoding=encoding,newline="") as f:
            first_line=f.readline()
            if not first_line.strip():
                return failure("empty_file",f"文件为空或只有空白字符：{path}")
            #读指针回到开头
            f.seek(0)
            reader=csv.DictReader(f)
            rows=list(reader)
    except UnicodeDecodeError as e:
        return failure("file_encoding",f"编码错误（当前{encoding}）:{e}")
    except Exception as e:
        return failure("read_csv_error",str(e))

    duration=int((time.time()-start_time)*1000)
    return success(
        data=rows,
        metrics={
            "row_count":len(rows),
            "duration_ms":duration
        }
    )

def read_json(path:str):
    start_time=time.time()
    try:
        with open(path,"r",encoding="utf-8") as f:
            data=json.load(f) #转变成python对象
            return success(data,{
                "duration_ms":int((time.time()-start_time)*1000)
            })
    except FileNotFoundError:
        return failure("file_not_found",f"文件不存在：{path}")
    except json.JSONDecodeError as e:
        return failure("json_decode_error",str(e))
    except Exception as e:
        return failure("read_json_error",str(e))