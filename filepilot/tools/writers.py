"""创建文件"""
import time
import os
import json
import csv
from filepilot.tools.contracts import success,failure

#强制限定输出根目录
OUTPUT_DIR="output"

def safe_join_output(filename:str):
    name=filename.lstrip("/\\") #把出现在开头的"\"""/"都删掉

    if name.startswith("output/"):
        name=name[len("output/"):]
    elif name.startswith("output\\"):
        name=name[len("output\\"):]
        
    if not name or name in(".",".."): #name为空，或者为output本身/output的父目录
        return failure("invalid_filename","文件名为空或非法")

    abs_output=os.path.realpath(OUTPUT_DIR) #绝对路径
    full_path=os.path.join(abs_output,name) #拼起来
    abs_target=os.path.realpath(full_path) #再删一次

    try:
        inside=os.path.commonpath([abs_output,abs_target]) ==abs_output #公共前缀路径
    except ValueError:
        inside=False

    if not inside or abs_target==abs_output:
        return failure("security_error","禁止写入output目录之外的路径")
    return full_path

def write_file(filename:str,data,format:str=None):
    """
    filename:文件名
    data:要写入的数据
    format:可选，显示指定格式，默认根据后缀名推断
    """
    start_time=time.time() #开始时间

    #1.安全沙箱限制
    safety_result=safe_join_output(filename)
    if isinstance(safety_result,dict): #说明安全函数返回了failure
        return safety_result

    full_path=safety_result #绝对安全路径
    #2.判断写入格式
    if not format:
        if filename.lower().endswith(".csv"):
            format="csv"
        elif filename.lower().endswith(".json"):
            format="json"
        else:
            return failure("invalid_format","无法推断格式，请使用.csv或.json后缀，或显示传入format")

    if format not in ("csv","json"):
        return failure("invalid_format","仅支持写入.csv或.json格式")

    #3.自动创建目录
    dir_name=os.path.dirname(full_path)
    if dir_name:
        os.makedirs(dir_name,exist_ok=True)
    #4.写入
    try:
        if format=="json":
            with open(full_path,"w",encoding="utf-8") as f:
                json.dump(data,f,ensure_ascii=False,indent=2) #dump--转为字符串直接写进文件
            record_count=len(data) if isinstance(data,(list,dict)) else 1
        elif format=="csv":
            if not isinstance(data,list) or (data and not isinstance(data[0],dict)):
                return failure("invalid_data","写入CSV时，data必须是字典组成的列表")
            if not data:
                #如果数据是空列表，写一个空文件
                open(full_path,"w").close()
                record_count=0
            else:
                #提取第一行表头作为键
                fieldnames=list(data[0].keys())
                with open(full_path,"w",encoding="utf-8-sig",newline="") as f:
                    writer=csv.DictWriter(f,fieldnames=fieldnames) #确定往f里面写，列顺序按fieldnames
                    writer.writeheader()
                    writer.writerows(data) #写多行
                record_count=len(data)
    except Exception as e:
        return failure("write_error",f"写入失败：{e}")
    #5.返回
    metrics={
        "path":full_path,
        "record_count":record_count,
        "duration_ms":int((time.time()-start_time)*1000)
    }

    return success({"message":"文件写入成功","path":full_path},metrics)