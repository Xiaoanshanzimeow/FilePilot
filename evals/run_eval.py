import os
import sys
import json
import time
import traceback
import argparse
from pathlib import Path
from collections import Counter
from evals.setup import prepare_task
from evals.checkers import check_task,load_trace,extract_recovery_events
from filepilot.agent.loop import run_agent
from evals.report import write_report,write_stability_report

TASKS=Path("evals/tasks.jsonl")
TASKS_EXT=Path("evals/tasks_ext.jsonl")
RESULTS=Path("evals/results")

def load_tasks(path:Path=TASKS):
    lines=path.read_text(encoding="utf-8").splitlines() #按行拆分，返回字符串列表
    return [json.loads(l) for l in lines if l.strip()]

def filepilot_target(user_input,user_answer=None,sandbox_context=None):
    """FilePilot默认target：把run_agent包装成统一契约
    对上：给run_one，对下接run_agent
    """
    return run_agent(user_input,user_answer=user_answer,sandbox_context=sandbox_context)

def collect_metrics(res,passed,duration_s):
    """把[passed]拆成多维原始值，稳定性留到B阶段填"""
    trace=load_trace(res.get("trace"))
    tool_calls=[s for s in trace if s.get("event")=="tool_call"]
    recovery_events=extract_recovery_events(trace)

    return {
        "correctness":1 if passed else 0, #正确性（1/0）
        "robustness":len(recovery_events), #鲁棒性（触发几次纠错）
        "cost_tool_calls":len(tool_calls), #成本（工具调用次数）
        "latency_s":duration_s, #延迟
        "stability":None, #B阶段填
    }
#==========假target验证解耦=============
def fake_target(user_input,user_answer=None,sandbox_context=None):
    return {
        "status":"done",
        "result":"假装完成了",
        "trace": None
    }
#========================================

def run_one(task:dict,target=None)->dict:
    """跑一条任务，返回结构化结果。任何异常都捕获，不中断整体。"""

    target=target or filepilot_target

    started=time.time()
    result={
        "id":task["id"],
        "category":task["category"],
        "passed":False,
        "reason":"",
        "duration_s":0,
        "status":"error",
        "trace_path":None,
        "details":{},
        "metrics":None
    }

    res={} #防止exception时抛错
    passed=False

    try:
        context=prepare_task(task)

        #T30得mock需要agent内部配合；先用简化方案，跑完后检查
        res=target(task["input"],sandbox_context=context)

        #记录第一轮的状态
        first_turn_status=res.get("status","unknown")

        #多轮澄清，第一轮反问后，把用户补充答案喂回去继续第二轮
        followup=task.get("followup_answer")
        if followup:
            res=target(task["input"],user_answer=followup,sandbox_context=context)

        result["status"]=res.get("status","unknown")
        result["trace_path"]=res.get("trace")

        #判分
        passed,reasons,details=check_task(task,res,context)

        #多轮澄清的强制校验逻辑
        details["first_turn_status"]=first_turn_status
        if task.get("clarify_first") and first_turn_status!="need_clarification":
            passed=False
            reasons.append(f"第一轮未反问（status={first_turn_status}）")

        result["passed"]=passed
        result["reason"]=";".join(reasons) if reasons else "ok"
        result["details"]=details

    except Exception as e:
        result["status"]="exception"
        result["reason"]=f"{type(e).__name__}:{e}"
        result["details"]={"traceback":traceback.format_exc()}

    result["duration_s"]=round(time.time()-started,2)
    result["metrics"]=collect_metrics(res,passed,result["duration_s"])
    return result

def _load_previous(current_path):
    """找上一次数据方便diff"""
    files=[p for p in RESULTS.glob("*.json") if p!=current_path and not p.name.startswith("stability_")] #这个目录下查找所有后缀为 .json 的文件
    if not files:
        return None
    latest=max(files,key=lambda p:p.stat().st_mtime)
    return json.loads(latest.read_text(encoding="utf-8"))

def run_stability(tasks,n):
    """同一task跑n次，统计通过率和flakiness"""
    rows=[]
    for task in tasks:
        passes=0
        fail_reasons=Counter() #空计数器
        #这个循环跑 n 遍，但我不在乎当前是第几遍，也不需要用这个序号
        for _ in range(n):
            r=run_one(task)
            if r["passed"]:
                passes+=1
            else:
                fail_reasons[r["reason"]]+=1
        rate=passes/n
        flaky= 0<passes<n
        rows.append({
            "id":task["id"],
            "category":task["category"],
            "n":n,
            "passed":passes,
            "rate":rate,
            "flaky":flaky,
            "top_failure_reasons":fail_reasons.most_common(3)
        })
        flag="FLAKY" if flaky else ("PASS" if passes==n else "FAIL")
        print(f"{task['id']} [{task['category']}] {passes}/{n} ({rate:.0%}) {flag}")
        for reason,cnt in fail_reasons.most_common(3):
            print(f"    {cnt}× {reason}")

    return rows

def main():

    parser=argparse.ArgumentParser(description="FilePilot eval") #创建解析器
    parser.add_argument("--repeat",type=int,default=1,help="同一 task 跑 N 次 （稳定性测试）") #添加--repeat参数
    parser.add_argument("--task",help="只跑指定 task id，如 T21") #添加--task参数
    parser.add_argument("--version",default=None,help="结果版本号（默认v1）")
    parser.add_argument("--fail-on-failure",action="store_true",help="有失败就退出码非零（供CI标红）")
    args=parser.parse_args() #执行解析

    tasks=load_tasks(TASKS)
    ext_tasks=load_tasks(TASKS_EXT) if TASKS_EXT.exists() else []
    all_tasks=tasks+ext_tasks
    if args.task:
        tasks = [t for t in tasks if t["id"] == args.task]
        ext_tasks = [t for t in ext_tasks if t["id"] == args.task]
        all_tasks=[t for t in all_tasks if t["id"]==args.task]

    #===稳定性模式：只统计通过率，不写常规report
    if args.repeat>1:
        rows=run_stability(all_tasks,args.repeat)
        RESULTS.mkdir(parents=True,exist_ok=True)
        out=RESULTS/f"stability_{args.task}_n{args.repeat}.json"
        out.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
        write_stability_report(rows)
        print(f"\n稳定性结果 -> {out}")
        print(f"稳定性报告 -> {RESULTS/'stability.md'}")
        return
    
    #===一般模式
    results=[]

    #回归集
    for i,task in enumerate(tasks,1): #默认索引从1开始
        print(f"[回归{i}/{len(tasks)}] {task['id']} [{task['category']}] ...",end="",flush=True)
        r=run_one(task,filepilot_target)
        r["set"]="regression"
        results.append(r)
        mark="PASS" if r["passed"] else "FAIL"
        print(f"{mark} ({r['duration_s']}s) {r['reason'][:80]}")

    #扩展集
    for i,task in enumerate(ext_tasks,1): #默认索引从1开始
        print(f"[扩展{i}/{len(ext_tasks)}] {task['id']} [{task['category']}] ...",end="",flush=True)
        r=run_one(task,filepilot_target)
        r["set"]="extension"
        results.append(r)
        mark="PASS" if r["passed"] else "FAIL"
        print(f"{mark} ({r['duration_s']}s) {r['reason'][:80]}")

    RESULTS.mkdir(parents=True,exist_ok=True)
    version=args.version or os.environ.get("EVAL_VERSION") or "v1" #命令行 --version > 环境变量 EVAL_VERSION > 默认 v1
    out=RESULTS/f"{version}.json"
    out.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")

    previous=_load_previous(out)
    write_report(results,previous)

    #汇总
    print(f"\n结果已保存 -> {out}")
    print_summary(results)

    if args.fail_on_failure:
        failed=[r for r in results if not r["passed"]]
        if failed:
            print(f"\n× {len(failed)}条失败，退出码1")
            sys.exit(1)

def print_summary(results):
    #按回归集和扩展集分别输出
    for set_name,label in (("regression","回归集（冻结30条）"),("extension","扩展集（新增能力）")):
        subset=[r for r in results if r.get("set")==set_name]
        if not subset:
            continue
            
        by_cat={}
        for r in subset:
            by_cat.setdefault(r["category"],{"total":0,"passed":0})
            by_cat[r["category"]]["total"]+=1
            if r["passed"]:
                by_cat[r["category"]]["passed"]+=1
                
        passed=sum(1 for r in subset if r["passed"])
        print(f"\n【{label}】通过 {passed}/{len(subset)}")
        for cat,d in by_cat.items():
            print(f"  {cat}: {d['passed']}/{d['total']}")

    # 总体耗时依然全量统计
    avg = sum(r["duration_s"] for r in results) / len(results)
    print(f"\n平均耗时: {avg:.2f}s")
    print(f"总耗时: {sum(r['duration_s'] for r in results):.2f}s")


if __name__ == "__main__":
    main()
