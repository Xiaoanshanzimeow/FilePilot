import json
import time
import traceback
from pathlib import Path

from evals.setup import prepare_task,apply_mock_hook
from evals.checkers import check_task
from filepilot.agent.loop import run_agent

TASKS=Path("evals/tasks.jsonl")
TASKS_EXT=Path("evals/tasks_ext.jsonl")
RESULTS=Path("evals/results")

def load_tasks(path:Path=TASKS):
    lines=path.read_text(encoding="utf-8").splitlines() #按行拆分，返回字符串列表
    return [json.loads(l) for l in lines if l.strip()]

def run_one(task:dict)->dict:
    """跑一条任务，返回结构化结果。任何异常都捕获，不中断整体。"""
    started=time.time()
    result={
        "id":task["id"],
        "category":task["category"],
        "passed":False,
        "reason":"",
        "duration_s":0,
        "status":"error",
        "trace_path":None,
        "details":{}
    }

    try:
        context=prepare_task(task)

        #T30得mock需要agent内部配合；先用简化方案，跑完后检查
        res=run_agent(task["input"],sandbox_context=context)

        #记录第一轮的状态
        first_turn_status=res.get("status","unknown")

        #多轮澄清，第一轮反问后，把用户补充答案喂回去继续第二轮
        followup=task.get("followup_answer")
        if followup:
            res=run_agent(task["input"],user_answer=followup,sandbox_context=context)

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
    return result

def main():
    results=[]

    tasks=load_tasks(TASKS)
    for i,task in enumerate(tasks,1): #默认索引从1开始
        print(f"[回归{i}/{len(tasks)}] {task['id']} [{task['category']}] ...",end="",flush=True)
        r=run_one(task)
        r["set"]="regression"
        results.append(r)
        mark="PASS" if r["passed"] else "FAIL"
        print(f"{mark} ({r['duration_s']}s) {r['reason'][:80]}")

    #扩展集
    ext_tasks=load_tasks(TASKS_EXT) if TASKS_EXT.exists else []
    for i,task in enumerate(ext_tasks,1): #默认索引从1开始
        print(f"[扩展{i}/{len(ext_tasks)}] {task['id']} [{task['category']}] ...",end="",flush=True)
        r=run_one(task)
        r["set"]="extension"
        results.append(r)
        mark="PASS" if r["passed"] else "FAIL"
        print(f"{mark} ({r['duration_s']}s) {r['reason'][:80]}")

    RESULTS.mkdir(parents=True,exist_ok=True)
    version=input("\n保存为哪个版本？（如v1） >").strip() or "v1"
    out=RESULTS/f"{version}.json"
    out.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")

    #汇总
    print(f"\n结果已保存 -> {out}")
    print_summary(results)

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
