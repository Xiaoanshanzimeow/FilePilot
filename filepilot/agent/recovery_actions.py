"""
确定性（代码）与不确定性（大模型）的边界在哪里。
Agent = LLM（大脑）+ Memory（记忆）+ Tools（手脚）+ Planning（规划）。
编码、拼错、缺参
"""
from filepilot.tools.readers import read_csv

def retry_with_encoding(tool_name:str,args:dict,encodings:list[str]):
    """换编码重试read_csv"""
    if tool_name !="read_csv":
        return None
    for enc in encodings:
        new_args={**args,"encoding":enc} #**args解包，把原来参数的键值对放进新参数里，"encoding":enc 强制加上或覆盖encoding
        result=read_csv(**new_args)
        if result["ok"]:
            result["metrics"]["recovered_by"]=f"encoding={enc}"
            return result
    return None

def detect_similar_field(tool_name:str,args:dict,missing:str,rows:list):
    """
    从rows的第一行表头里找与missing最接近的字段名
    简单策略：忽略大小写、编辑距离<=2
    """

    if not rows or not isinstance(rows,list):
        return None
    headers=list(rows[0].keys())
    target=missing.lower()
    for h in headers:
        if h.lower() == target:
            return h
        if _edit_distance(h.lower(),target)<=2:
            return h
    return None

def _edit_distance(a:str,b:str)->int:
    """
    简单Levenshtein距离
    编辑距离：把一个字符串 a 变成另一个字符串 b，最少需要多少次「单字符编辑操作」
    """
    if len(a) <len(b): #保证a长b短
        a,b=b,a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            curr.append(min(
                curr[j - 1] + 1,
                prev[j] + 1,
                prev[j - 1] + (ca != cb),
            ))
        prev = curr
    return prev[-1]

def infer_arg(tool_name:str,args:dict,rows:list):
    """
    group_stats缺value_field时，从rows里找数值字段
    取第一个所有非空值都是int/float的字段
    """  
    if tool_name !="group_stats":
        return None
    if not rows or not isinstance(rows, list):
        return None
    if "value_field" in args and args["value_field"]: #args里面有value_field，且不为None
        return None
    if not rows:
        return None
    
    headers=list(rows[0].keys())
    for h in headers:
        #排除分组依据字段
        if h in (args.get("group_by"),):
            continue
        #提取该字段所有非空值
        values=[r.get(h) for r in rows if r.get(h) is not None]
        #如果这一列全是int或float型
        if values and all(isinstance(v,(int,float)) for v in values):
            return h
    return None
