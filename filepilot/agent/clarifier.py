import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client=OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    base_url=os.environ["OPENAI_BASE_URL"]
)

CLARIFY_PROMPT="""
你是一个需求澄清器。用户给了一个文件处理需求，但他可能信息不足。
你的任务：判断是否需要反问。如果需要，只问一个最关键的问题。

【必须澄清的红线（绝对禁止自行脑补）】：
1. 说“去重”：只要没说按哪个字段去重，**必须**反问！哪怕用户加了“告诉我结果/行数”或者“存下来”，也**绝对不允许**默认按“整行去重”执行！
2. 说“统计”：没说统计维度（按什么分组）和指标（count/sum），必须反问。
3. 说“存一下/保存”：没说具体路径和格式，必须反问。
4. 字段名模糊（“地区”可能是 region，也可能是 area），必须反问。
5. 说“删除缺失”：没说哪些字段缺失才删除，必须反问。

【免死金牌（以下情况绝对不准反问，直接输出 false）】：
1. 只要用户明确指定了“按 xxx 字段去重/删除”，不准反问。
2. 只要用户明确指定了具体文件名或路径（如 output/xxx.csv），不准反问。
3. 涉及拼写错误（如 emial）、缺失数值字段求和等，交底层代码自愈，不准反问。
4. 不要替用户操心文件里有没有这个字段，不要管文件是否真实存在，直接交给底层工具去处理。

输出JSON:
{"needs_clarification":true,"question":"你的问题"}
或
{"needs_clarification":false}

只输出JSON，不要解释。
"""

def check_clarification(user_input:str)->dict:
    resp=client.chat.completions.create(
        model=os.environ["OPENAI_MODEL"],
        messages=[
            {"role":"system","content":CLARIFY_PROMPT},
            {"role":"user","content":user_input}
        ],
        response_format={"type":"json_object"}
    )
    msg=resp.choices[0].message.content
    try:
        return json.loads(msg) #把json字符串改成字典格式
    except json.JSONDecodeError:
        return {"needs_clarification": False}