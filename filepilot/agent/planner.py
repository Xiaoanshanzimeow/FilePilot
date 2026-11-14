"""显式规则---先让模型输出下一步计划，可人工审核---防止顺序错误等问题"""
import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client=OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    base_url=os.environ["OPENAI_BASE_URL"]
)

PLAN_PROMPT="""
你是一个任务规划器。用户会给你一个文件处理需求。
你的任务是输出一个JSON计划，不要执行任何工具。

计划格式：
{
    "steps":[
        {"id":1,"tools":"工具名","purpose":"这一步做什么","depends_on":[]},
        {"id":2,"tools":"工具名","purpose":"这一步做什么","depends_on":[1]},
    ],
    "final_output":"最终输出描述"
}

规则：
- 只使用这些工具：read_csv,read_json,clean,group_stats,write_file
- depends_on填依赖的step id
- 如果信息不足，输出{"needs_clarification":true,"question":"你的问题"}
- 只有当需求本身包含清洗操作（去重、去缺失、字段校验）时，才需要在统计前加清洗步骤，且统计必须依赖该清洗步骤；如果需求没有清洗，统计直接依赖读取步骤即可。
- 文件是否存在、数据是否合法、字段是否存在等，都不需要在规划阶段确认——直接规划读取/处理步骤，执行阶段自然会返回结果或错误。只有用户需求本身不明确（缺少关键参数、目标字段、目标路径）时才输出 needs_clarification。
"""

def make_plan(user_input:str)->dict:
    resp=client.chat.completions.create(
        model=os.environ["OPENAI_MODEL"],
        messages=[
            {"role":"system","content":PLAN_PROMPT},
            {"role":"user","content":user_input}
        ],
        response_format={"type":"json_object"}
    )

    raw=resp.choices[0].message.content
    return json.loads(raw) #json字符串->dict

#plan=make_plan("读取 data/users.csv，按 email 去重，删除 region 缺失的行，按 region 分组计数，写到 output/region_count.csv")
#print(json.dumps(plan,ensure_ascii=False,indent=2)) #json可视化