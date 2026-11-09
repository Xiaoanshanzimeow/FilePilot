import json
import time
from pathlib import Path

class Tracer:
    def __init__(self,log_dir="logs"):
        self.log_dir=Path(log_dir) #原样保留了传入的字符串,转成了path类型，可以调用函数
        self.log_dir.mkdir(exist_ok=True) #创建一个目录（文件夹），如果这个目录已经存在了，也不要报错，直接跳过就行
        self.path=self.log_dir/f"run_{int(time.time())}.jsonl"#按时间戳给每次跑都生成一个新的文件
        self.steps=[]

    def _write_to_disk(self,entry):
        #实时追加写盘
        with open(self.path,"a",encoding="utf-8") as f:
            f.write(json.dumps(entry,ensure_ascii=False,default=str)+"\n")

    def record(self,step:int,event:str,**fields): #关键字参数打包
        entry={
            "ts":time.time(),
            "step":step,
            "event":event,
            **fields
        }
        self.steps.append(entry)
        self._write_to_disk(entry)

    def record_tool_call(self,step,tool,args,result):
        entry={
            "ts":time.time(),
            "step":step,
            "event":"tool_call",
            "tool":tool,
            "args":_safe(args),
            "ok":result.get("ok"),
            "error_type":(result.get("error") or {}).get("type"),
        }

        if entry["error_type"] == "unrecoverable":
            details = (result.get("error") or {}).get("details") or {}
            if details.get("original_error"):
                entry["error_type"] = details["original_error"]

        #把完整的metrics存下来
        metrics=result.get("metrics")
        if metrics:
            entry["metrics"]=_safe(metrics)

        #把data存下来
        data=result.get("data")
        if data is not None:
            if isinstance(data,list):
                entry["data_len"]=len(data)
                entry["data"]=_safe(data[:50])
            else:
                entry["data"]=_safe(data)
        
        #recovery相关逻辑       
        rec=result.get("recovery")
        if rec:
            entry["recovery"]=rec
        metrics=result.get("metrics") or {}
        if metrics.get("recovered_from"):
            entry["recovered_from"]=metrics["recovered_from"]
        if metrics.get("recovery_action"):
            entry["recovery_action"] = metrics["recovery_action"]
        self.steps.append(entry)
        self._write_to_disk(entry)

    def record_clarify(self,question,answer):
        entry={
            "ts":time.time(),
            "event":"clarify",
            "question":question,
            "answer":answer
        }
        self.steps.append(entry)
        self._write_to_disk(entry)

    def record_plan(self,plan):
        entry={
            "ts":time.time(),
            "event":"plan",
            "plan":plan
        }
        self.steps.append(entry)
        self._write_to_disk(entry)

    def save(self):
        return str(self.path)

def _safe(obj):
    """
    如果 args 是个正常的字典（比如 {"path": "data/users.csv"}），json.dumps 能成功，_safe 就会把原样的字典 return 回去。
    只有当 args 里包含了无法转成 JSON 的“妖魔鬼怪”时，它才会被强制转成字符串。
    因为最后存到trace.json文件，但json很挑剔
    """
    try:
        json.dumps(obj) 
        return obj
    except (TypeError,ValueError):
        return str(obj)