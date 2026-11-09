import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

#创建一个ai客户端
client=OpenAI(api_key=os.environ["OPENAI_API_KEY"],base_url=os.environ["OPENAI_BASE_URL"])

#发一条对话请求
resp=client.chat.completions.create(
    model=os.environ["OPENAI_MODEL"],
    messages=[
        {"role":"system","content":"你是一个简洁的助手。"}, #给ai设置身份，定调，程序员写给ai的
        {"role":"user","content":"用一句话解释什么是tool calling。"}]) #用户发给ai

#打印回答
print(resp.choices[0].message.content)

#ai是无记忆的，每次调用对他来说都是第一次见面，他之所以记得上下文，是需要你塞历史记录给他
