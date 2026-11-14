import re
import os
from filepilot.agent.errors import classify,ErrorType
from filepilot.agent.recovery import decide_recovery,MAX_RETRIES
from filepilot.agent.recovery_actions import retry_with_encoding,detect_similar_field,infer_arg
from filepilot.agent.replanner import suggest_similar_files
from filepilot.agent.degrade import graceful_failure
from filepilot.agent.sandbox import check_read_path,check_write_path
from filepilot.tools.contracts import failure

def _execute_with_recovery(name,args,tool_context,tool_registry):
    """
    执行工具，失败时按recovery decision尝试恢复
    tool_context保存中间结果（如rows），供恢复动作使用
    """
    ok,err=True,None
    if name in ("read_csv","read_json"):
        ok,err=check_read_path(args.get("path",""))
    elif name=="write_file":
        ok,err=check_write_path(args.get("filename",""))

    if not ok:
        return failure("path_violation",err)

    result=tool_registry[name](**args)
    if result["ok"]:
        return result
    error_type=classify(result)
    decision=decide_recovery(error_type,{
        "tool_name":name,
        "args":args,
        "attempt":tool_context.get("attempt",{}).get(name,0),
        "missing_field":_extract_missing(result)
    })

    recovered=None

    if decision.action=="retry_with_encoding":
        recovered=retry_with_encoding(name,args,decision.payload["encodings"])

    elif decision.action=="detect_similar_field":
        rows=tool_context.get("last_rows") #上一读的原始rows
        missing=decision.payload.get("missing")
        if rows and missing:
            correct=detect_similar_field(name,args,missing,rows)
            if correct: #找到了
                new_args={**args}
                #如果缺失参数是value_field--stats
                if "value_field" in args and args["value_field"] == missing:
                    new_args["value_field"] = correct
                #如果缺失参数在required_fields里，替换它--clean
                if "required_fields" in new_args and isinstance(new_args["required_fields"],list):
                    new_args["required_fields"]=[correct if f == missing else f for f in new_args["required_fields"]]
                #如果缺失字段恰好也是去重字段，替换它--clean
                if "dedupe_by" in args and args["dedupe_by"]==decision.payload["missing"]:
                    new_args["dedupe_by"]=correct
                #新参数重试
                recovered=tool_registry[name](**new_args)

    elif decision.action=="infer_arg":
        """
        其他必填参数，Pydantic会校验。
        但是value_field它是在agg=sum的条件下必填，在Pydantic里面他还是选填，所以要单独处理它
        """
        rows=tool_context.get("last_rows")
        if rows:
            guessed=infer_arg(name,args,rows)
            if guessed:
                args={**args,"value_field":guessed}
                recovered=tool_registry[name](**args)

    elif decision.action=="ask_user":
        if error_type==ErrorType.FILE_NOT_FOUND:
            path=args.get("path") or args.get("filename") or ""
            #中间文件不存在的情况：读output下的文件，且文件不存在
            if path.startswith("output/") and not os.path.exists(path):
                result["recovery"]={
                    "action":"replan",
                    "reason":f"中间文件{path}不存在，需要重跑生成它的步骤",
                    "missing_path":path
                }
            else:
                similar=suggest_similar_files(path)
                if similar:
                    result["recovery"]={
                        "action":decision.action,
                        "reason":f"文件不存在，但是找到了相似文件：{similar}",
                        "suggestions":similar,
                        "needs_user_input":True
                    }
                else:
                    result["recovery"]={
                        "action":decision.action,
                        "reason":"文件不存在，请提供正确路径",
                        "needs_user_input":True
                    }

    elif decision.action=="retry":
        if tool_context.get("attempt",{}).get(name,0)<MAX_RETRIES:
                retried=tool_registry[name](**args)
                if retried.get("ok"):
                    recovered=retried

    if recovered:
        """
        # 如果你打印 error_type 本身：
        # 输出：ErrorType.FILE_NOT_FOUND

        # 如果你打印 error_type.value：
        # 输出：file_not_found
        """
        recovered["recovery"]={
            "action":decision.action,
            "recovered_from":error_type.value,
            "reason":f"自愈成功，动作{decision.action}"
        }
        return recovered
    
    #自愈失败，交给大模型处理
    if not recovered and (decision.action=="report" or "recovery" not in result):
        rows = tool_context.get("last_rows",[])
        partial={
            "last_known_rows":rows[:5] if isinstance(rows, list) else [] #限制在5条，防止爆token
        }
        return graceful_failure(name,error_type,decision.reason,partial)

    if "recovery" not in result:
        result["recovery"]={"action":decision.action,"reason":decision.reason}
    return result

def _extract_missing(result):
    """从failure的detail里抽missing字段，即看message"""
    msg=result.get("error",{}).get("message","") #?
    if isinstance(msg,str) and "缺少字段" in msg:
        m=re.search(r"\['(\w+)'\]",msg)
        if m:
            return m.group(1)
    return None
