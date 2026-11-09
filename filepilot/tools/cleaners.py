"""用Python代码数据清洗---去重、去缺失、字段校验、返回metrics"""
from filepilot.tools.contracts import success,failure

def clean(rows,dedupe_by=None,required_fields=None,drop_missing=True):
    """
    rows:要清晰的数据
    dedupe_by:按哪个字段去重
    required_fields:要求必须包含的字段列表
    drop_missing:是否丢弃字段为空的行
    """
    #in：对字典查key；对列表查元素；对字符串查子串

    #1.判断类型
    if not isinstance(rows,list):
        return failure("invalid_input","rows必须是list")

    required_fields = required_fields or [] #为了line:35

    rows_in=len(rows)
    #2.必须包含字段检查
    if required_fields:
        for row in rows:
            missing=[
                f for f in required_fields if f not in row
            ]
            if missing:
                return failure("missing_field",f"缺少字段：{missing}")
    #3.剔除空值
    cleans=rows
    missing_removed=0
    if drop_missing:
        before=len(cleans)
        cleans=[
            row for row in cleans 
            if all(row.get(f) not in [None,""] for f in required_fields) 
            #for--生成器对象，生成一系列True or False（row.get(f) not in [None,""]的结果）；all--判断所有都为True
        ]
        missing_removed=before-len(cleans)
    #4.去重
    duplicates_removed=0
    if dedupe_by:
        if cleans and dedupe_by not in cleans[0]:
            return failure("missing_field",f"缺少字段：['{dedupe_by}']")
        seen=set()
        new_cleans=[]
        for row in cleans:
            if row.get(dedupe_by) in seen:
                duplicates_removed+=1
                continue
            seen.add(row.get(dedupe_by))
            new_cleans.append(row)
        cleans=new_cleans
    #5.返回结果
    return success(cleans,{
        "rows_in":rows_in,
        "rows_out":len(cleans),
        "missing_removed":missing_removed,
        "duplicates_removed":duplicates_removed
    })