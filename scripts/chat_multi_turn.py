#多轮对话+错误处理
import os
import time
from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

client=OpenAI(api_key=os.environ["OPENAI_API_KEY"],base_url=os.environ["OPENAI_BASE_URL"])

messages=[
    {"role":"system","content":"你是一个简洁的助手。"},
    {"role":"user","content":"我叫小明。"}
]

for i in range(2):
    start_time=time.time()
    try:
        resp=client.chat.completions.create(
            model=os.environ["OPENAI_MODEL"],
            messages=messages)
    except Exception as e:
        print(f"出错：{e}")
        break
    end_time=time.time()
    elapsed=end_time-start_time
    print(f"本轮响应耗时:{elapsed}秒")
    msg=resp.choices[0].message.content
    print("assistant:",msg)
    if resp.usage:
        print(
            f"token消耗:输入{resp.usage.prompt_tokens}，输出{resp.usage.completion_tokens}，总计{resp.usage.total_tokens}")
    messages.append({"role":"assistant","content":msg})
    if i==0:
        messages.append({"role":"user","content":"我叫什么？"})
#第一次发送，得到她的回答，存入历史，问她相关问题；第二次发送，得到回答
