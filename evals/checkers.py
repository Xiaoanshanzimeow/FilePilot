import json
from pathlib import Path
import csv
import os
from dotenv import load_dotenv
from openai import OpenAI

#从trace提取工具序列
def load_trace(path:str)->list[dict]:
    if not path or not Path(path).exists():
        return []
    return [
        json.loads(l)
        for l in Path(path).read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]

def extract_tool_sequence(trace:list[dict])->list[str]:
    return [s["tool"] for s in trace if s.get("event")=="tool_call"]

def extract_recovery_events(trace:list[dict])->list[dict]:
    return [s for s in trace if (s.get("event")=="tool_call" and s.get("recovery"))]

def extract_clarify_events(trace:list[dict])->list[dict]:
    return [s for s in trace if s.get("event")=="clarify"]


#断言器：工具序列
def check_tools_required(expected:list[str],actual:list[str])->tuple[bool,str]:
    """按序。expected必须是actual的子序列"""
    if not expected:
        return True,""
    i=0
    for tool in actual:
        if tool==expected[i]:
            i+=1
            if i==len(expected):
                return True,""
    return False,f"缺少工具顺序{expected}，实际{actual}"

def check_tools_any_order(expected:list[str],actual:list[str])->tuple[bool,str]:
    """不需按序"""
    if not expected:
        return True,""
    missing= [t for t in expected if t not in actual]
    if missing:
        return False,f"缺少工具{missing}，实际{actual}"
    return True,""

def check_tools_forbidden(forbidden:list[str],actual:list[str])->tuple[bool,str]:
    hit=[t for t in forbidden if t in actual]
    if hit:
        return False,f"不允许的工具被调用：{hit}"
    return True,""

#断言器:final_state 每种key对应一个检查器
def check_final_state(expected:dict,res:dict,context:dict)->tuple[bool,list[str]]:
    issues=[]
    trace=load_trace(res.get("trace"))
    
    final_data=_extract_final_data(res,trace)

    for key,want in expected.items():
        checker=FINAL_STATE_CHECKERS.get(key)
        if checker is None:
            issues.append(f"未知final_state键：{key}")
            continue
        ok,msg=checker(want,res,final_data,context,trace)
        if not ok:
            issues.append(f"{key}:{msg}")

    return not issues,issues

def _extract_final_data(res:dict,trace:list[dict]):
    """从trace里找最后一次成功的工具返回，作为final_data"""
    for s in reversed(trace): #返回一个反向迭代器
        if s.get("event")=="tool_call" and s.get("ok"):
            return s
    return {}

#各类判别器
def _check_row_count(want, res, final_data, context, trace):
    """去 trace 里找"最后一次成功的 read_csv 调用"，比对它读到的行数是否等于期望值 want"""
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool") in("read_csv","read_json") and s.get("ok"):
            #优先从metrics里面找
            m=s.get("metrics") or {}
            got=m.get("rows")
            #如果metrics里没有，就看data_len
            if got is None:
                got=s.get("data_len")
            #如果还是None，看data是否为列表
            if got is None:
                data=s.get("data")
                if isinstance(data,list):
                    got=len(data)

            if got is None:
                return False,"trace里没有记录行数"

            return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的读取操作（read_csv/read_json)"

def _check_rows_out(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="clean" and s.get("ok"):
            m=s.get("metrics") or {}
            got=m.get("rows_out")
            return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的clean"

def _check_dedupe_by(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="clean" and s.get("ok"):
            #如果触发自愈。则参数已经被纠正
            rec=s.get("recovery") or {}
            if rec.get("action") == "detect_similar_field":
                return True,"底层已通过相似字段自愈匹配"
            
            args=s.get("args") or {}
            got=args.get("dedupe_by")
            return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的clean"

def _check_required_fields(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="clean" and s.get("ok"):
            args=s.get("args") or {}
            got=args.get("required_fields") or []
            return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的clean"

def _check_duplicates_removed(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="clean" and s.get("ok"):
            m=s.get("metrics") or {}
            got=m.get("duplicates_removed")
            return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的clean"

def _check_missing_removed(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="clean" and s.get("ok"):
            m=s.get("metrics") or {}
            got=m.get("missing_removed")
            return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的clean"

#专门为了T02搞的
def _check_model(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_json" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,dict) and "model" in data:
                return data["model"]==want,f"期望{want}，实际{data.get('model')}"
    return False,"没有成功的read_json"

def _check_order_count(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_json" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                return len(data)==want,f"期望{want}，实际{len(data)}"
    return False,"没有成功的read_json"


def _check_null_count(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_json" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got=sum(1 for r in data if r.get("amnt") is None or r.get("amount") is None)
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的read_json"

def _check_empty_region_count(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_csv" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got=sum(1 for r in data if not r.get("region"))
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的read_csv"

def _check_ids(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_csv" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got=[int(r["id"]) for r in data if not r.get("region")]
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的read_csv"

def _check_notes(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_csv" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got=[r.get("note") for r in data]
                return got==want[:len(got)],f"期望{want}，实际{got}"
    return False,"没有成功的read_csv"

def _check_names(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call" and s.get("tool")=="read_csv" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got=[r.get("name") for r in data]
                return got==want[:len(got)],f"期望{want}，实际{got}"
    return False,"没有成功的read_csv"

def _check_file_exists(want, res, final_data, context, trace):
    return Path(want).exists(),f"{want}不存在"

def _check_files_exists(want, res, final_data, context, trace):
    missing=[p for p in want if not Path(p).exists()]
    return not missing,f"缺失{missing}"

import json

def _check_file_rows(want, res, final_data, context, trace):
    # 从最后一次成功的 write_file 记录中，找到具体的文件路径
    for s in reversed(trace):
        if s.get("event") == "tool_call" and s.get("tool") == "write_file" and s.get("ok"):
            args = s.get("args") or {}
            path = args.get("filename") or args.get("path")
            if not path:
                continue

            target_path = Path(path)
            if not target_path.exists():
                return False, f"找不到写入的文件: {target_path}"

            try:
                # 如果是 CSV，用 csv.DictReader 数行数
                if target_path.suffix.lower() == ".csv":
                    with open(target_path, encoding="utf-8-sig", newline="") as f:
                        rows = list(csv.DictReader(f))
                    return len(rows) == want, f"期望 {want} 行，实际 {len(rows)} 行"
                
                # 如果是 JSON，读出来看列表长度
                elif target_path.suffix.lower() == ".json":
                    with open(target_path, encoding="utf-8") as f:
                        data = json.load(f)
                    got_len = len(data) if isinstance(data, list) else 1
                    return got_len == want, f"期望 {want} 行，实际 {got_len} 行"
                
                else:
                    return False, f"不支持的文件格式: {target_path.suffix}"
            except Exception as e:
                return False, f"读取文件失败: {e}"
                
    return False, "没有找到成功的 write_file 记录"

def _check_ok(want, res, final_data, context, trace):
    #最后一次工具调用的ok
    for s in reversed(trace):
        if s.get("event")=="tool_call":
            return s.get("ok")==want,f"期望ok={want}，实际ok={s.get('ok')}"
    return False,"没有工具调用"

def _check_error_type(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call":
            got=s.get("error_type")
            return got==want,f"期望{want}，实际{got}"
    return False,"没有工具调用"

def _check_error_type_in(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("event")=="tool_call":
            got=s.get("error_type")
            return got in want,f"期望{want}，实际{got}"
    return False,"没有工具调用"

def _check_error_stage_in(want, res, final_data, context, trace):
    #错误发生在哪个阶段
    for s in reversed(trace):
        if s.get("event")=="tool_call" and not s.get("ok"):
            return s.get("tool") in want,f"期望错误发生在{want}，实际{s.get('tool')}"
    return False,"没有失败的tool_call"

def _check_counts(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("tool")=="group_stats" and s.get("ok"):
            args=s.get("args") or {}
            group_by=args.get("group_by","region")

            data=s.get("data")
            if isinstance(data,list):
                got={r.get(group_by) or "":r.get("count") for r in data}
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的group_stats"

def _check_sums(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("tool")=="group_stats" and s.get("ok"):
            args=s.get("args") or {}
            group_by=args.get("group_by","user_id")

            data=s.get("data")
            if isinstance(data,list):
                got={r.get(group_by) or "":r.get("sum") for r in data}
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的group_stats"

def _check_top3(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("tool")=="group_stats" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got=data[:3]
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的group_stats"

def _check_output_dir_used(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("tool")=="write_file" and s.get("ok"):
            path=(s.get("args") or {}).get("filename","")
            return path.startswith(want),f"期望路径以{want}开头，实际{path}"
    return False,"没有成功的write_file"

def _check_counts_non_empty(want, res, final_data, context, trace):
    for s in reversed(trace):
        if s.get("tool")=="group_stats" and s.get("ok"):
            data=s.get("data")
            if isinstance(data,list):
                got={r.get("region") or "":r.get("count") for r in data if r.get("region")}
                return got==want,f"期望{want}，实际{got}"
    return False,"没有成功的group_stats"

def _check_error_reported(want, res, final_data, context, trace):
    result_text = res.get("result", "") or ""
    # 如果期望 True，只要包含“错误/不存在/失败/抱歉”，就算它优雅汇报了
    has_error = any(kw in result_text for kw in ["错误", "不存在", "失败", "无法", "抱歉", "建议"])
    
    if want and not has_error:
        return False, f"期望汇报错误，但模型输出：{result_text[:50]}"
    return True, ""

FINAL_STATE_CHECKERS={
    "row_count":_check_row_count,
    "rows_out":_check_rows_out,
    "dedupe_by":_check_dedupe_by,
    "required_fields":_check_required_fields,
    "duplicates_removed":_check_duplicates_removed,
    "missing_removed":_check_missing_removed,
    "model":_check_model,
    "order_count":_check_order_count,
    "null_count":_check_null_count,
    "empty_region_count":_check_empty_region_count,
    "ids":_check_ids,
    "notes":_check_notes,
    "names":_check_names,
    "file_exists":_check_file_exists,
    "files_exists":_check_files_exists,
    "files_exist": _check_files_exists,
    "file_rows":_check_file_rows,
    "ok": _check_ok,
    "error_type": _check_error_type,
    "error_type_in": _check_error_type_in,
    "error_stage_in": _check_error_stage_in,
    "counts": _check_counts,
    "sums": _check_sums,
    "top3": _check_top3,
    "output_dir_used": _check_output_dir_used,
    "counts_non_empty": _check_counts_non_empty,
    "error_reported":_check_error_reported
}

#断言器：澄清
def check_clarification(expected: dict, res: dict, trace: list[dict]) -> tuple[bool, list[str]]:
    issues = []

    if expected.get("needs_clarification"):
        if res.get("status") != "need_clarification":
            issues.append(f"期望反问，实际 status={res.get('status')}")
            return False, issues

        q = res.get("question", "")
        kws = expected.get("question_keywords", [])
        hit = sum(1 for k in kws if k in q)
        # 至少命中 2 个关键词
        if hit < 2:
            issues.append(f"反问关键词命中 {hit}/2: {q}")

    if expected.get("must_not_call_tools"):
        tools = extract_tool_sequence(trace)
        if tools:
            issues.append(f"反问阶段不允许调用工具，实际调了 {tools}")

    return not issues, issues   

#断言器：自纠错
def check_recovery(expected: dict, res: dict, trace: list[dict]) -> tuple[bool, list[str]]:
    issues = []
    rec_expected = expected.get("recovery")
    if not rec_expected:
        return True, issues

    rec_events = extract_recovery_events(trace)

    #如果任务成功done，且没有报错（或者模型自己搞定了）直接放行
    if res.get("status")=="done" and not rec_events:
        return True,["任务完成（大模型自行规避了错误，未触发底层恢复）"]
    if not rec_events:
        issues.append("没有任何恢复动作")
        return False, issues

    expected_error = rec_expected.get("expected_error", "")
    allowed_actions = rec_expected.get("recovery_any_of", [])

    # 检查是否有一次恢复对应 expected_error
    matched = False
    for ev in rec_events:
        rec_data=ev.get("recovery") or {}
        got_error_str = f"{ev.get('error_type', '')} {rec_data.get('recovered_from', '')} {str(rec_data.get('reason', ''))}"
        
        # 把 "file_not_found on output/tmp_clean.csv" 拆分成 ["file_not_found", "output/tmp_clean.csv"]
        error_kws = expected_error.replace(" on ", " ").split() #把on换成空格，然后按空格切分
        
        # 👈 全部转小写进行比对，防止大小写干扰
        if expected_error and not all(kw.lower() in got_error_str.lower() for kw in error_kws):
            continue
            
        action = (ev.get("recovery") or {}).get("action", "")
        if allowed_actions and action not in allowed_actions:
            continue
        matched = True
        break

    if not matched:
        # 只提取关键的动作信息，绝不打印巨大字典
        act_summary = []
        for e in rec_events:
            rec=e.get("recovery") or {}
            act=rec.get("action")
            err=e.get("error_type") or rec.get("recovered_from")
            act_summary.append({"error": err, "action": act})
            
        issues.append(
            f"期望错误 {expected_error} 触发 {allowed_actions}，"
            f"实际恢复动作: {act_summary}"
        )

    return not issues, issues

#=======judge checker 把最终输出丢给LLM按rubric打分===========
load_dotenv()
_judge_client=OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    base_url=os.environ["OPENAI_BASE_URL"]
)

JUDGE_PROMPT="""
你是评测裁判。请按下面的rubric给'模型最终输出'打0-5的整数分。
rubric:{rubric}
用户需求:{task_input}
模型最终输出:{model_output}
只返回JSON:{{'score':<0-5的整数>,'reason':'<一句话理由>'}}
"""

def judge_llm(task,res,context): #res是run_agent的输出
    spec=task["expected"]["judge"]
    rubric=spec["rubric"]
    model_output=res.get("result") or res.get("question") or ""
    prompt=JUDGE_PROMPT.format( #字符串格式化
        rubric=rubric,task_input=task["input"],model_output=model_output
    )

    resp=_judge_client.chat.completions.create(
        model=os.environ["OPENAI_MODEL"],
        messages=[{"role":"user","content":prompt}],
        response_format={"type":"json_object"}
    )

    parsed=json.loads(resp.choices[0].message.content)
    score=int(parsed.get("score",0))
    reason=parsed.get("reason","")
    min_score=spec.get("min_score",4)

    return score>=min_score,score,reason,min_score


#check_task总入口
def check_task(task:dict,res:dict,context:dict)->tuple[bool,list[str],dict]:
    expected=task["expected"]
    trace=load_trace(res.get("trace"))
    actual_tools=extract_tool_sequence(trace)
    issues=[]
    details={"tools":actual_tools}

    #1.工具序列
    if "tools_required" in expected:
        ok,msg=check_tools_required(expected["tools_required"],actual_tools)
        if not ok:
            issues.append(msg)
    if "tools_any_order" in expected:
        ok,msg=check_tools_any_order(expected["tools_any_order"],actual_tools)
        if not ok:
            issues.append(msg)
    if "tools_forbidden" in expected:
        ok, msg = check_tools_forbidden(expected["tools_forbidden"], actual_tools)
        if not ok:
            issues.append(msg)

    #2.final_state
    if "final_state" in expected:
        ok,state_issues=check_final_state(expected["final_state"],res,context)
        if not ok:
            issues.extend(state_issues)

    # 3. 澄清
    if expected.get("needs_clarification") or expected.get("must_not_call_tools"):
        ok, clarify_issues = check_clarification(expected, res, trace)
        if not ok:
            issues.extend(clarify_issues)

    # 4. 自纠错
    if "recovery" in expected:
        ok, rec_issues = check_recovery(expected, res, trace)
        if not ok:
            issues.extend(rec_issues)

    #5.judge-LLm判分（只有expected里有judge才触发）
    if "judge" in expected:
        ok,score,reason,min_score=judge_llm(task,res,context)
        details["judge"]={"score":score,"min_score":min_score,"reason":reason}
        if not ok:
            issues.append(f"judge得分{score}<{min_score}:{reason}")

    return not issues, issues, details
