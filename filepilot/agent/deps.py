"""依赖校验：把planner产出的depends_on变成真正生效的约束
plan 结构（planner.py 产出）：
{
    "steps": [
        {"id":1, "tools":"read_csv", "purpose":"...", "depends_on":[]},
        {"id":2, "tools":"clean",    "purpose":"...", "depends_on":[1]},
        ...
    ],
    "final_output":"..."
}
"""

def _norm(sid)->str:
    """id可能是int或str，统一转str便于对比"""
    return str(sid)

def build_plan_index(plan:dict):
    """
    把plan展开成执行引擎好用的结构。
    返回(ordered_ids,tool_by_id,deps_by_id)
    - ordered_ids:按顺序的step id列表（缺id时用1起的位置号兜底，保证可追踪）
    - tool_by_id:id->工具名
    - deps_by_id:id->依赖的id列表（已规范化）
    """
    raw_steps=plan.get("steps",[])
    ordered_ids=[]
    tool_by_id={}
    deps_by_id={}

    for i,s in enumerate(raw_steps):
        sid=_norm(s.get("id",i+1))
        ordered_ids.append(sid)
        tool_by_id[sid]=s.get("tools") or s.get("tool")
        deps_by_id[sid]=[_norm(d) for d in (s.get("depends_on") or [])]

    return ordered_ids,tool_by_id,deps_by_id

def validate_plan_deps(plan:dict)->list[str]:
    """
    静态校验depends_on是否合法：
    - 依赖的step必须存在
    - 依赖必须排在当前step之前（禁止自依赖/后向依赖）

    返回issues列表，空列表=合法
    """
    raw_steps=plan.get("steps",[])
    if not raw_steps:
        return ["计划为空，没有步骤"]

    ordered_ids,_tool_by_id,deps_by_id=build_plan_index(plan)
    pos={sid:i for i,sid in enumerate(ordered_ids)}
    issues=[]

    if len(set(ordered_ids))!=len(ordered_ids):
        issues.append("计划存在重复的step id")

    for i,sid in enumerate(ordered_ids):
        for d in deps_by_id.get(sid,[]):
            if d not in pos:
                issues.append(f"步骤{sid}依赖了不存在的步骤{d}")
            elif pos[d]>=i:
                issues.append(f"步骤{sid}依赖了其自身或排在其后的步骤{d}（依赖必须在前）")

    return issues