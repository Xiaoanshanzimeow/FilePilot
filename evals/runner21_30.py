import json
from pathlib import Path
from filepilot.agent.loop import run_agent

TASK=Path("evals/tasks.jsonl")

def load_tasks():
    #TASKS.read_text(encoding="utf-8")把path对象的文件读成一个字符串；.splitlines()按换行切成列表；l.strip()去掉首尾空白
    return [json.loads(l) for l in TASK.read_text(encoding="utf-8").splitlines() if l.strip()]

def run_clarify_task(task):
    """T21-T25:只验证是否反问"""
    res=run_agent(task["input"])
    if res.get("status")!="need_clarification":
        return False,f"没有反问，实际status={res.get('status')}"

    q=res.get("question","")
    kws=task["expected"].get("question_keywords",[])
    hit=sum(1 for k in kws if k in q)
    if hit<2:
        return False,f"反问关键词命中{hit}/2:{q}"
    return True,f"成功反问：{q}"

def run_recovery_task(task):
    """T26-T30:跑一次，看trace里有没有recovery"""
    res=run_agent(task["input"])

    if res.get("status") == "need_clarification":
        return False, f"被澄清拦截，问：{res.get('question')}"

    trace_path=res.get("trace")
    if not trace_path or not Path(trace_path).exists():
        return False,f"找不到Trace文件：{trace_path}"

    steps=[json.loads(l) for l in Path(trace_path).read_text(encoding="utf-8").splitlines()]

    recovered_actions = []
    for s in steps:
        # 提取底层自愈成功的动作
        if s.get("recovery_action"):
            recovered_actions.append(s["recovery_action"])
        # 提取 ask_user 或 replan 这种没触发成功自愈，但请求干预的动作
        elif s.get("recovery") and s["recovery"].get("action"):
            recovered_actions.append(s["recovery"]["action"])
            
    # 过滤掉可能存在的 None
    recovered_actions = [a for a in recovered_actions if a]

    # 1. 如果任务根本没完成（比如死循环），直接 Fail
    if res.get("status") != "done":
        return False, f"任务未完成，status={res.get('status')}"

    # 2. 任务完成了。检查出题人有没有期待特定的恢复动作
    rec_expected = task["expected"].get("recovery", {})
    expected_any_of = rec_expected.get("recovery_any_of", [])

    if expected_any_of:
        # 如果有恢复动作，检查是否匹配预期
        if recovered_actions:
            # 只要命中了预期列表里的任意一个，就算成功
            hit = any(action in expected_any_of for action in recovered_actions)
            if hit:
                return True, f"任务完成，且触发了预期恢复：{recovered_actions}"
            else:
                return False, f"任务完成了，但触发的恢复动作不符预期。实际: {recovered_actions}, 预期: {expected_any_of}"
        else:
            # 没有恢复动作，但任务完成了（大模型自己绕过坑了）
            return True, "任务完成（大模型自行规避了错误，未触发底层恢复）"
    
    # 3. 如果出题人没要求恢复动作，只要 done 就行
    return True, "任务完成"

def main():
    tasks=[t for t in load_tasks() if t["id"]>="T21"]
    passed=0

    for t in tasks:
        try:
            if t.get("category")=="需澄清":
                ok,reason=run_clarify_task(t)
            else:
                ok,reason=run_recovery_task(t)
        except Exception as e:
            ok,reason=False,f"代码异常崩溃：{e}"

        status_str="PASS" if ok else "FALSE"
        print(f"{t['id']}[{t.get('category','未知')}]{status_str}-{reason}")

        if ok:
            passed+=1
    print(f"\n最终得分：{passed}/{len(tasks)} passed")

if __name__=="__main__":
    main()
    
