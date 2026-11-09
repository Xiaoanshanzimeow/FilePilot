"""模型说“完成”时，检查计划步骤是否都执行、输出文件是否存在、数据是否合理。拦“模型谎称完成”"""
import re
from pathlib import Path

class ValidationResult:
    def __init__(self,ok:bool,issues:list):
        self.ok=ok
        self.issues=issues

def validate_completion(plan:dict,executed_tools:list,outputs:list)->ValidationResult:
    """
    模型说“完成”时调用
    - plan里每个step的tool都出现在executed_tools里吗？
    - plan提到的输出文件都真的存在吗？
    """
    issues=[]

    #1.计划覆盖检查（允许重试产生的重复，只要包含即可）
    planned_tools= [s["tools"] or s.get("tool") for s in plan.get("steps",[])]

    executed_set=set(executed_tools) #去重

    for expected in set(planned_tools):
        if expected not in executed_set:
            issues.append(f"计划要求的步骤{expected}未执行")

    #2.输出文件存在性
    #统计计划里有几个write_file
    planned_writes=sum(1 for t in planned_tools if t=="write_file")
    #去重：重试的时候写了两次同一个文件
    unique_outputs=set(outputs)
    if len(unique_outputs)<planned_writes:
        issues.append(f"计划要求写{planned_writes}个文件，但实际只成功写出了{len(unique_outputs)}个")
    #真实检查outputs的每个文件
    for path_str in unique_outputs:
        p=Path(path_str)
        if not p.exists():
            issues.append(f"工具声称写入了{path_str}，但该文件在磁盘上不存在")
        elif p.stat().st_size ==0: #拦截空文件
            issues.append(f"工具写入了{path_str}，但文件是空的（0 bytes）")

    return ValidationResult(ok=len(issues)==0,issues=issues)

