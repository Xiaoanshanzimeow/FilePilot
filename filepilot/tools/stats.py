"""数据分组统计"""
from filepilot.tools.contracts import success,failure

def group_stats(rows:list,group_by:str,agg:str="count",value_field:str=None):
    """
    rows:数据列表
    group_by:分组依据字段
    agg:聚合方式,支持count和sum
    value_field:当agg=sum时,对哪个字段数据求和
    """

    #1.检验rows类型
    if not isinstance(rows,list):
        return failure("invalid_input","rows必须是list")
    #2.检查聚合方式是否在选择之外
    if agg not in ("count","sum"):
        return failure("invalid_agg","仅支持count和sum聚合")
    #3.agg=sum时检验是否存在value_field
    if agg=="sum" and not value_field:
        return failure("missing_param","agg='sum'时必须提供value_field")
    #4.分组+count/sum
    group={}  # 用来临时存储分组结果，例如：{"东": {"count": 3, "sum": 150}, ...}

    for row in rows:
        key=row.get(group_by,None)
        if key not in group:
            group[key]={"count":0,"sum":0.0}
        group[key]["count"]+=1

        if agg=="sum":
            try:
                val=float(row.get(value_field,0))
                group[key]["sum"]+=val
            except (ValueError,TypeError):
                pass #如果这一行不是数字，比如空，直接跳过
    #5.格式化输出
    result=[]
    for key,data in group.items():
        item={group_by:key}
        if agg=="count":
            item[agg]=data["count"]
        elif agg=="sum":
            total=round(data["sum"],2)
            item[agg]=total
        result.append(item)

    result.sort(key=lambda x: str(x[group_by])) #按分组名称排序
    #6.返回结果
    return success(result,{
        "group_count":len(result),
        "total_rows_processed":len(rows)
    })