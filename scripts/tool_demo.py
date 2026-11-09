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
#tools列表：可以放多个工具；type：类型，告诉模型这是一个函数类型的工具；function：工具详情；
#name：工具名，唯一，小写字母+下划线，和函数名一致
#description：说清这个工具的作用、调用场景，多个工具的description别重复
#patameters：type--参数整体是一个键值对对象；properties--每个参数的具体定义，参数名:{类型，描述}
#required：必填参数列表
"""
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "函数名（snake_case，动词开头）",
            "description": "一句话说明：这个工具做什么、什么时候用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "必填参数1": {
                        "type": "string",
                        "description": "参数说明，可举例。"
                    },
                    "必填参数2": {
                        "type": "integer",
                        "description": "参数说明。"
                    },
                    "可选参数": {
                        "type": "string",
                        "enum": ["选项1", "选项2"],
                        "description": "参数说明。"
                    }
                },
                "required": ["必填参数1", "必填参数2"]
            }
        }
    },
    # 下一个工具...
]
"""
messages=[{"role":"system","content":"当用户询问天气时，必须调用 get_weather 工具，不要反问，不要闲聊。"},
          {"role":"user","content":"北京天气怎么样？"}]

resp=client.chat.completions.create(
    model=os.environ["OPENAI_MODEL"],
    messages=messages,
    tools=TOOLS,
    tool_choice="auto")

msg=resp.choices[0].message
print("content:",msg.content) #None，因为ai没有输出文字，她决定调工具
print("tool_calls:",msg.tool_calls) #id--调用的唯一标识；name--调用的工具名；arguments--ai决定的参数，是json字符串；type--类型
print("tool_calls_name:",msg.tool_calls[0].function.name)
print("tool_calls_arguments:",msg.tool_calls[0].function.arguments)

tc=msg.tool_calls[0]
args=json.loads(msg.tool_calls[0].function.arguments)
result=get_weather(**args) #*解包成位置参数，**解包成关键字参数

#把ai刚才“我要调用函数”这个决定写进历史
messages.append({
    "role":"assistant",
    "content":msg.content,
    "tool_calls":[
        {
            "id":tc.id,
            "type":"function",
            "function":{
                "name":tc.function.name,
                "arguments":tc.function.arguments
            }
        }
    ]
})

#把工具执行结果存进历史
messages.append({
    "role":"tool",
    "tool_call_id":tc.id,
    "content":json.dumps(result,ensure_ascii=False)
})

resp2=client.chat.completions.create(
    model=os.environ["OPENAI_MODEL"],
    messages=messages,
    tools=TOOLS
)

print(resp2.choices[0].message.content)

#tool_calling：用户问；ai决定调工具，生成tool_calls（工单）；我执行函数；我以role=tool回填结果；ai组织回答
"""
用户问问题：向 messages 中追加一条 role="user" 的消息。

AI 去 TOOLS 里找工具：模型读取 tools 参数（工具清单），根据用户意图判断是否需要调用工具，以及调用哪一个。

给出决策工单：模型返回一个 tool_calls 列表（包含 name、arguments、id），此时 content 通常为 None。

程序员按工单执行函数：解析 arguments（JSON 字符串转字典），通过 **args 传给本地 Python 函数执行。

把决策和结果回填进历史：

先将 AI 的决策（含 tool_calls 的 assistant 消息）append 回去。

再将函数执行结果以 role="tool" 和对应的 tool_call_id append 回去。

AI 根据结果组织语言回答：把扩长后的完整 messages 再次发给 API，模型生成最终的 content 并输出。
"""