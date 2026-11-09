from pathlib import Path

def suggest_similar_files(missing_path:str,search_dirs=("data","output")):
    """
    在data/和output/下找文件名最接近的文件
    """
    target=Path(missing_path).name.lower() #先把文件名由字符串类型包装成Path对象，.name取分隔符最后一部分
    candidates=[]
    for d in search_dirs:
        p=Path(d)
        if not p.exists():
            continue #判断目录是否存在 5830
        for f in p.iterdir(): #返回该目录下所有条目的迭代器，iterdir() 会遍历它的直接子项，并且把目录前缀拼到每一项上。
            if f.is_file():
                dist=_edit_distance(f.name.lower(),target)
                if dist<=3:
                    candidates.append((dist,str(f)))
    candidates.sort()
    return [path for _,path in candidates[:3]]#返回前三个，_占位dist

def replan_after_missing_file(plan:dict,failed_step_id:int,missing_path:str):
    """
    读中间文件失败时，把生成这个文件的上一步write重新插入计划
    即找到plan里面path参数等于missing_path的write步骤，从他开始重跑
    """
    new_steps=[]
    for s in plan["steps"]:
        if s["id"] < failed_step_id:
            new_steps.append(s)
    #把failed_step及后续加回来
    for s in plan["steps"]:
        if s["id"] >= failed_step_id:
            new_steps.append(s)

    return {**plan,"steps":new_steps}


def _edit_distance(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            curr.append(min(curr[j-1]+1, prev[j]+1, prev[j-1]+(ca != cb)))
        prev = curr
    return prev[-1]