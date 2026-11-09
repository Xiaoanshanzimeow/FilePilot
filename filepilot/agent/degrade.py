from filepilot.tools.contracts import failure
def graceful_failure(tool_name:str,error_type,reason:str,partial_outputs:dict):
    """
    恢复不了，不要裸崩。返回结构化失败+已完成的部分
    """
    return failure("unrecoverable",
                   f"{tool_name}失败且无法自动恢复：{reason}",
                   {
                       "original_error":error_type.value if error_type else None,
                       "partial_outputs":partial_outputs,
                       "suggestion":"请检查输入或补充信息后重试"
                   })