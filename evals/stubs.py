"""
判分器给的结论对不对---框架只认契约（结果 dict + trace schema），不认你是谁
known-answer test / golden master（已知答案测试）——用一组行为已知的假对象，验证测试工具本身的判断是否正确
"""
import json
from pathlib import Path
from evals.run_eval import run_one,load_tasks

def stub_ok(user_input,user_answer=None,sandbox_context=None):
    """反向stub：伪造一条正确的trace，验证框架能判pass"""
    trace=Path("evals/results")/"stub_ok_trace.jsonl"
    trace.parent.mkdir(parents=True,exist_ok=True)
    lines=[
        {
            "event":"tool_call",
            "tool":"read_csv",
            "ok":True,
            "metrics":{
                "rows":12,
            },
            "data_len":12
        }
    ]
    trace.write_text("\n".join(json.dumps(l) for l in lines),encoding="utf-8")
    return {
        "status":"done",
        "result":"共12行",
        "trace":str(trace)
    }

def stub_fail(user_input,user_answer=None,sandbox_context=None):
    return {
        "statue":"failed",
        "result":"模拟失败",
        "trace":None
    }

def stub_timeout(user_input,user_answer=None,sandbox_context=None):
    raise TimeoutError("模拟超时")


t01=load_tasks()[0] #T01
print(run_one(t01,stub_ok)["passed"]) #True
print(run_one(t01,stub_fail)["passed"]) #False
print(run_one(t01,stub_timeout)["status"]) #exception