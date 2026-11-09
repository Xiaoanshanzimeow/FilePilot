import os
import json
import traceback
from dotenv import load_dotenv
from openai import OpenAI

from filepilot.tools.cleaners import clean
from filepilot.tools.readers import read_csv,read_json
from filepilot.tools.stats import group_stats
from filepilot.tools.writers import write_file
from filepilot.agent.schemas import TOOLS,_validate_args
from filepilot.tools.contracts import success,failure
from filepilot.agent.planner import make_plan
from filepilot.agent.recovery_executor import _execute_with_recovery
from filepilot.agent.replanner import replan_after_missing_file
from filepilot.agent.degrade import graceful_failure
from filepilot.agent.errors import ErrorType
from filepilot.agent.clarifier import check_clarification
from filepilot.agent.trace import Tracer
from filepilot.agent.validator import validate_completion
from filepilot.agent.deps import build_plan_index,validate_plan_deps
from evals.setup import apply_mock_hook


load_dotenv()

client=OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    base_url=os.environ["OPENAI_BASE_URL"]
    )

#工具白名单---只允许名单内的对象通过
TOOL_REGISTRY={
    "read_csv":read_csv,
    "read_json":read_json,
    "clean":clean,
    "group_stats":group_stats,
    "write_file":write_file
}

def _normalize_arguments(raw):
    """
    兼容不同provider：
    OpenAI/DeepSeek返回JSON字符串，
    某些Qwen兼容层可能直接返回dict
    """
    if isinstance(raw,dict):
        return raw
    if isinstance(raw,str) and raw.strip(): #strip()---去除字符串开头结尾的空白字符（空格、\t、\n）
        return json.loads(raw)
    return {}

def _rewrite_paths(name:str,args:dict,sandbox_context:dict |None)->dict:
    """如果传入了 sandbox_context，把 data/ 和 output/ 相对路径重写到沙箱目录。"""
    if not sandbox_context:
        return args
    new_args=args.copy()

    target_key="filename" if name=="write_file" else "path"
    path=new_args.get(target_key)

    if not path or not isinstance(path,str):
        return new_args

    #重写data/
    if path.startswith("data/"):
        rel=path[len("data/"):] #去掉data/前缀
        new_args[target_key]=str(sandbox_context["data_dir"]/rel)

    #重写output/
    if path.startswith("output/"):
        # eval 模式下，output 仍然用真实的 output/，但如果在沙箱内隔离也可以
        # 这里我们按原计划，把 output 留在真实的 output/，由 run_eval 负责清理
        rel=path[len("output/"):]
        new_args[target_key]=str(sandbox_context["output_dir"]/rel)

    return new_args

mock_deleted_once = False #测T30

def _execute_plan(plan,full_input,max_steps,tracer:Tracer,use_plan=True,sandbox_context=None):
    """
    专门负责执行的引擎
    包含了原来的for 循环、沙箱校验、自愈恢复和结果验证
    """

    #容器
    executed_tools=[]
    outputs=[]
    tool_context={
        "attempt":{},
        "last_rows":[]
    }
    planned_tools=[]
    cursor=0

    ordered_ids=[]
    deps_by_id={}
    completed_ids=set()

    system_content="你是一个文件处理助手，用中文和用户交流。你可以调用工具来处理 CSV/JSON 文件。请一步一步来，每次只做一个工具调用。如果信息不足，先问用户，不要猜。"

    #判断是否有规划
    if use_plan:
        ordered_ids,tool_by_id,deps_by_id=build_plan_index(plan)
        planned_tools=[tool_by_id[sid] for sid in ordered_ids]
        system_content+="\n\n请严格遵循以下执行计划：\n"+json.dumps(plan,ensure_ascii=False)

    messages=[
        {"role":"system","content":system_content},
        {"role":"user","content":full_input}
    ]

    for step in range(max_steps):
        #发起一轮对话
        resp=client.chat.completions.create(
            model=os.environ["OPENAI_MODEL"],
            messages=messages,
            tools=TOOLS,
            tool_choice="auto"
        )

        msg=resp.choices[0].message

        messages.append(msg)

        #没有tool_calls，触发结果验证
        if not msg.tool_calls:
            vr=validate_completion(plan,executed_tools,outputs)
            #验证失败
            if not vr.ok:
                tracer.record(step,event="validation_failed",issues=vr.issues)
                messages.append({
                    "role":"user",
                    "content":"验证失败，不要声称完成。问题：\n" + "\n".join(vr.issues) + "\n请重新检查计划，并调用工具修复上述缺失。"
                })
                continue #没完成，继续下一轮循环调工具做

            #验证成功
            return {
                "status":"done",
                "result":msg.content,
                "executed_tools":executed_tools,
                "outputs":outputs
            }

        #有tool_calls，执行工具
        for tc in msg.tool_calls:
            name=tc.function.name
            args=_normalize_arguments(tc.function.arguments)
            validated_args=None

            #有规划
            if use_plan:
                #游标大于计划工具数
                if cursor>=len(planned_tools):
                    result=failure("plan_violation","计划已执行完毕，请不要继续调用工具")
                else:
                    expected=planned_tools[cursor] #计划工具名
                    step_id=ordered_ids[cursor]
                    unmet=[d for d in deps_by_id.get(step_id,[]) if d not in completed_ids] #在依赖里面，但不在完成里面
                    if unmet:
                        result=failure("plan_violation",f"步骤{step_id}的依赖步骤{unmet}尚未完成，不能执行")
                    #工具对应错误
                    if name!=expected:
                        result=failure("plan_violation",f"步骤错误，当前是第{cursor+1}步，必须调用{expected}，但你调用了{name}")
                    else:
                        validated_args,arg_error=_validate_args(name,args)
                        #参数不对
                        if arg_error:
                            result=arg_error
                        else:
                            
                            #重写路径（注入沙箱）
                            validated_args=_rewrite_paths(name,validated_args,sandbox_context)

                            #======触发mock hook（针对T30读文件被删的情况）=========
                            if sandbox_context:
                                if name in ("read_csv","read_json"):
                                    apply_mock_hook(sandbox_context,step,name)

                            try:            
                                result=_execute_with_recovery(name,validated_args,tool_context,TOOL_REGISTRY)                               
                                
                                if result.get("recovery",{}).get("action")=="replan":
                                    missing_path=result["recovery"]["missing_path"]
                                    print(f"发现中间文件{missing_path}不存在，开始重规划")
                                    new_plan=replan_after_missing_file(plan,cursor+1,missing_path)

                                    if new_plan:
                                        plan=new_plan
                                        tracer.record_plan(plan)
                                        #重规划后重新解析依赖图
                                        ordered_ids,tool_by_id,deps_by_id=build_plan_index(plan)
                                        planned_tools=[tool_by_id[sid] for sid in ordered_ids]

                                        found_idx=-1
                                        for idx,step_item in enumerate(plan.get("steps",[])):
                                            new_tool_name=step_item.get("tools") or step_item.get("tool")
                                            purpose=step_item.get("purpose","")
                                            if new_tool_name=="write_file" and missing_path in purpose:
                                                found_idx=idx
                                                break
                                        if found_idx!=-1:
                                            cursor=found_idx
                                            max_steps += 3 #重规划消耗步数
                                            target_tool=planned_tools[cursor]
                                            result["recovery"]["reason"]=f"中间文件{missing_path}意外丢失，请立刻重新执行{target_tool}进行覆盖！"
                                        else:
                                            result["recovery"]["action"]="report"
                                            result["recovery"]["reason"]="找不到生成该文件的步骤，系统无法自动恢复"
                                
                                #总而言之工具执行成功（重规划的cursor调过了不动了）
                                if result.get("ok") and result.get("recovery",{}).get("action")!="replan":
                                    #标记当前step_id已完成
                                    if cursor<len(ordered_ids):
                                        completed_ids.add(ordered_ids[cursor])
                                    cursor+=1
                                print(f"\n[Trace 追踪] 工具: {name} | Metrics: {result.get('metrics')}\n")
                            except Exception as e:
                                traceback.print_exc()
                                result=failure("tool_execution_error",str(e))

            #没有规划
            else:          
                validated_args,arg_error=_validate_args(name,args)
                if arg_error:
                    result=arg_error
                else:
                    try:
                        result=_execute_with_recovery(name,validated_args,tool_context,TOOL_REGISTRY)
                    except Exception as e:
                        traceback.print_exc()
                        result=failure("tool_execution_error",str(e))

            #工具执行完毕
            actual_args=validated_args if validated_args is not None else args
            tracer.record_tool_call(step,name,actual_args,result)

            #拦截ask_user
            if result.get("recovery",{}).get("action")=="ask_user":
                return {
                    "status":"need_clarification",
                    "result":result["recovery"].get("reason"),
                    "question":result["recovery"].get("reason","文件不存在，请提供正确路径"),
                    "executed_tools":executed_tools,
                    "outputs":outputs
                }

            if not result.get("ok") and (result.get("error") or {}).get("type") == "unrecoverable":
                return {
                    "status": "failed",
                    "result": json.dumps(result, ensure_ascii=False),
                    "executed_tools": executed_tools,
                    "outputs": outputs
                }
            
            if result.get("ok") and name in ("read_csv","read_json"):
                data = result.get("data",[])
                # 👇 加上这句检查：只有它是列表（list）的时候，才存进去！
                if isinstance(data, list):
                    tool_context["last_rows"] = data
            if not result.get("ok"):
                tool_context["attempt"][name]=tool_context["attempt"].get(name,0)+1

            if result.get("ok"):
                executed_tools.append(name)
                if name=="write_file":
                    real_path=result.get("data",{}).get("path","")
                    if real_path:
                        outputs.append(real_path)

            messages.append({
                "role":"tool",
                "tool_call_id":tc.id,
                "content":json.dumps(result,ensure_ascii=False,default=str)
            })

    #耗尽max_steps
    partial={
        "last_rows":tool_context.get("last_rows",[])[:5],
        "attempts":tool_context.get("attempt",{})
    }
    degrade_result=graceful_failure(
        tool_name="整个任务",
        error_type=ErrorType.MAX_STEPS,
        reason=f"达到最大步数：{max_steps}，Agent陷入死循环或任务过于复杂",
        partial_outputs=partial
    )

    return {
        "status":"max_step_exceeded",
        "result":json.dumps(degrade_result,ensure_ascii=False,indent=2),
        "executed_tools":executed_tools,
        "outputs":outputs
    }

"""
msg:
ChatCompletionMessage(
    content=None, 
    role='assistant', 
    function_call=None, 
    tool_calls=[
        ChatCompletionMessageToolCall(
            id='call_abc123', 
            function=Function(arguments='{"path":"data/users.csv"}', name='read_csv'), 
            type='function'
        )
    ]
)
JSON形式：
{
    "role": "assistant",
    "content": null,
    "tool_calls": [
        {
            "id": "call_abc123",
            "type": "function",
            "function": {
                "name": "read_csv",
                "arguments": "{\"path\":\"data/users.csv\"}"
            }
        }
    ]
}
"""
def run_agent(user_input:str,user_answer:str=None,max_steps:int=20,sandbox_context:dict=None):
    """
    生产级极简流水线（无状态API）
    专供批量eval和Web后端使用
    """
    tracer=Tracer(log_dir="logs")

    #记录开始
    tracer.record(step=0,event="run_start",input=user_input)

    #1.第一轮澄清
    if user_answer is None:
        clarify=check_clarification(user_input)
        if clarify.get("needs_clarification"):
            q=clarify.get("question") or "请补充更多信息"
            tracer.record_clarify(q,None)
            return {
                "status":"need_clarification",
                "question":q,
                "original_input":user_input
            }

    #2.拼装输入
    if user_answer:
        tracer.record_clarify(None,user_answer)
        full_input=f"{user_input}\n用户补充：{user_answer}"
    else:
        full_input=user_input

    #3.规划
    plan=make_plan(full_input)
    #静态校验---检查plan对不对
    dep_issues=[] if plan.get("needs_clarification") else validate_plan_deps(plan)
    if dep_issues:
        tracer.record(step=0,event="plan_dep_issues",issues=dep_issues)
        retry_plan=make_plan(full_input+"\n注意：上一次计划的 depends_on 有误，请确保每个 depends_on 引用的步骤存在、且排在当前步骤之前。）")
        if not retry_plan.get("needs_clarification") and not validate_plan_deps(retry_plan):
            plan=retry_plan
    
    tracer.record_plan(plan)
    if plan.get("needs_clarification"):
        q=plan.get("question","")
        tracer.record_clarify(q,None)
        return {
            "status":"need_clarification",
            "question":q,
            "original_input":full_input
        }

    #4.执行
    result=_execute_plan(
        plan=plan,
        full_input=full_input,
        max_steps=max_steps,
        tracer=tracer,
        use_plan=True,
        sandbox_context=sandbox_context
        )

    #5.收尾
    trace_path=tracer.save()
    tracer.record(step=-1,event="run_end",status=result["status"])

    result["trace"]=trace_path

    return result
"""
run_agent()成功返回格式如下：
{
  "status": "done",
  "result": "大模型输出的最终自然语言文本（例如：任务已完成，文件保存在...）",
  "executed_tools": [
    "read_csv",
    "clean",
    "write_file"
  ],
  "outputs": [
    "/home/xiaohan/FilePilot/output/deduplicated.csv"
  ],
  "trace": "logs/run_1793266094.jsonl"
}
"""

"""
TOOLS---给大模型看，可能会出错
ARG_SCHEMAS---自己做安检
"""
