import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client=OpenAI(api_key=os.environ["OPENAI_API_KEY"],base_url=os.environ["OPENAI_BASE_URL"])

def get_weather(city:str)->dict:
    """查询指定城市的天气
    Args:
        city:城市名称，如“北京”
    """
    return {"city":city,"weather":"晴","temp":25}

TOOLS=[
    {
        "type":"function",
        "function":{
            "name":"get_weather",
            "description":"查询指定城市的天气",
            "parameters":{
                "type":"object",
                "properties":{
                    "city":{"type":"string","description":"城市名，如北京"}
                },
                "required":["city"]
            }
        }
    }
]

TOOL_REGISTRY={
    "get_weather":get_weather
}

def run_agent(user_input:str,max_steps:int=5): #类型注解给框架看，实则为user_input,max_steps=5
    messages=[
        {"role":"system","content":"你是一个智能问答助手，可调用工具进行回答"},
        {"role":"user","content":user_input}
    ]

    for step in range(max_steps):
        resp=client.chat.completions.create(
            model=os.environ["OPENAI_MODEL"],
            messages=messages,
            tools=TOOLS,
            tool_choice="auto" #注意是字符串
        )

        msg=resp.choices[0].message

        assistant_msg={"role":"assistant","content":msg.content}

        if msg.tool_calls:
            assistant_msg["tool_calls"]=[
                {
                    "id":tc.id,
                    "type":tc.type,
                    "function":{
                        "name":tc.function.name,
                        "arguments":tc.function.arguments
                    }
                }
                for tc in msg.tool_calls #列表推导式，把建空列表、循环拼字典、append浓缩成一行---[对每个元素的操作 for 元素 in 原列表]
            ]
        messages.append(assistant_msg)

        if not msg.tool_calls: #不调工具
            return msg.content,messages

        for tc in msg.tool_calls:
            name=tc.function.name
            args=json.loads(tc.function.arguments) #tc.function.arguments是json字符串

            if name not in TOOL_REGISTRY:
                result={"ok":False,"error":f"未知工具{name}"}
            else:
                try:
                    result=TOOL_REGISTRY[name](**args) #**解包关键字参数，args必须是字典
                except Exception as e:
                    result={"ok":False,"error":str(e)}

            messages.append({
                "role":"tool",
                "tool_call_id":tc.id,
                "content":json.dumps(result,ensure_ascii=False) #字符串
            })
    return "达到max_steps，任务未完成",messages

#------test------
print(run_agent("南京今天温度如何？南京今天是否有发生车祸？"))

"""
messages字段结构：
1.role=system:content必需，name可选
2.role=user：content必需，name可选
3.role=assistant：content必需，tool_calls可选，name可选
4.role=tool：tool_call_id必需，content必需

tool_calls结构：
{
    "id":
    "type":
    "function":{
        "name":
        "arguments":
    }
}
"""    

"""
总结：
Agent完整流程：

开始：设 system（立规矩） ➡️ 用户发消息。

AI 决策：

    不需要工具：返回 content（非 None），对话结束。

    需要工具：返回 content=None，且带 tool_calls 清单。

程序员干活：

    先回填 AI 的决策（role="assistant"，包含 tool_calls）。

    去 TOOL_REGISTRY 查工具。

    重点：必须用 json.loads 把字符串参数转成字典，然后执行！把结果回填（role="tool"）。
  
循环：带着完整历史再次请求 AI。

    直到 AI 觉得够了（返回 content）➡️ 结束并返回。

    直到达到 max_steps 上限 ➡️ 强制结束并返回保底提示。
"""