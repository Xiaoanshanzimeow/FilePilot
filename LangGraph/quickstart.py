from dotenv import load_dotenv
from langchain.tools import tool
from langchain_openai import ChatOpenAI
import os

#环境变量载入
load_dotenv()

#1.初始化模型和工具
model=ChatOpenAI(
    model=os.environ["OPENAI_MODEL"],
    base_url=os.environ["OPENAI_BASE_URL"],
    api_key=os.environ["OPENAI_API_KEY"]
)

@tool
def multiply(a:int,b:int)->int:
    """Multiply `a` and `b`.

    Args:
        a: First int
        b: Second int
    """
    return a*b

@tool
def add(a:int,b:int)->int:
    """Adds `a` and `b`.

    Args:
        a: First int
        b: Second int
    """
    return a+b

@tool
def divide(a:int,b:int)->int:
    """Divide `a` and `b`.

    Args:
        a: First int
        b: Second int
    """
    return a/b

##工具给模型
tools=[add,multiply,divide] #进列表
tools_by_name={ #建映射
    tool.name:tool for tool in tools
}
model_with_tools=model.bind_tools(tools) #让模型知道自己可以调用哪些工具

#2.定义状态
from langchain.messages import AnyMessage #各种类型的消息
from typing_extensions import TypedDict,Annotated #定义字典的结构和字段类型；给类型附加额外信息
import operator #提供运算操作

##状态结构---消息记录+LLM调用次数
###langgraph自带MessagesState类，这里是重写
####langgraph自带的MessagesState可以理解为class MessagesState(TypedDict):    messages: Annotated[list[AnyMessage], add_messages]
class MessagesState(TypedDict):
    messages: Annotated[list[AnyMessage],operator.add] #消息列表；字段更新规则--追加
    llm_calls: int #LLM调用次数

#3.定义模型节点model node
##整体关系：state保存用户消息和历史记录，node读取state调用LLM返回更新结果，state更新
from langchain.messages import SystemMessage #系统消息

def llm_call(state:MessagesState):
    """
    LLM decides whether to call a tool or not
    接受一个参数，state里面可以读取messages和llm_calls
    模型节点只负责决定是否调用工具，不执行
    SystemMessage 系统消息；HumanMessage 用户发送的消息；AIMessage AI返回的消息；ToolMessage 工具消息---XXMessage(content="")
    """
    return {
        "messages":[
            model_with_tools.invoke(
                [
                    SystemMessage(content="You are a helpful assistant tasked with performing arithmetic on a set of inputs.")
                ]
                + state["messages"]
            ) #调用大模型，让它生成回答或工具调用请求，等待返回结果---AIMessage对象
        ],
        "llm_calls":state.get("llm_calls",0)+1
    }
"""
llm_call() 执行时，返回新增的消息。

LangGraph 接收到 Node 的返回值。

LangGraph 根据 operator.add 自动合并新旧 messages。

合并后的 State 成为后续节点可以读取的当前状态。
"""
"""
model_with_tools.invoke()的返回值可能结构如下：
AIMessage(
    content="",
    tool_calls=[
        {
            "name": "add",
            "args": {"a": 3, "b": 4},
            "id": "call_123"
        }
    ]
)
"""

#4.定义工具节点tool node
from langchain.messages import ToolMessage

def tool_node(state:MessagesState):
    """Perform the tool call"""
    result=[]

    for tool_call in state["messages"][-1].tool_calls: #-1是最后一条，即最新追加的
        tool=tools_by_name[tool_call["name"]] #根据名字找工具
        observation=tool.invoke(tool_call["args"]) #执行Python工具函数
        result.append(
            ToolMessage(
                content=observation,
                tool_call_id=tool_call["id"]
            )
        )

    return {"messages":result}

#5.定义结束逻辑--判断函数
##工具执行完之后要再次调用LLM，让他组织最终回答
###条件边
from typing import Literal
from langgraph.graph import END
def should_continue(state:MessagesState)->Literal["tool_node",END]: #只是编译会有问题，执行时没问题;Literal表示与其返回两种之一
    """Decide if we should continue the loop or stop"""
    messages=state["messages"]
    last_message=messages[-1] #刚执行完的LLM会返回一条AIMessage，要判断LLM有没有做出调用工具的决策
    if last_message.tool_calls:
        return "tool_node"
    return END

#6.构建并编译Agent
from langgraph.graph import StateGraph,START

agent_builder=StateGraph(MessagesState) #agent_builder是以State为基础的Graph，MessagesState是状态结构

agent_builder.add_node("llm_call",llm_call) #添加模型节点，命名+函数名
agent_builder.add_node("tool_node",tool_node) #添加工具节点

agent_builder.add_edge(START,"llm_call") #开始后先调用LLM
agent_builder.add_conditional_edges("llm_call",should_continue,["tool_node",END]) #出发；判断函数；跳转
agent_builder.add_edge("tool_node","llm_call") #调工具节点后一定要调LLM

agent=agent_builder.compile() #编译，生成可执行对象

#7.运行Agent
from langchain.messages import HumanMessage

input_messages=[HumanMessage(content="Add 3 and 4.")]
final_state=agent.invoke({"messages":input_messages}) #调用编译后的Graph，启动整个工作流
for m in final_state["messages"]:
    m.pretty_print()

"""
其他
1.每个节点执行完后，graph自动按return的key更新state
2.节点返回的是 State 的局部更新，不是必须返回整个 State。
3.在 LangChain 中使用 @tool 装饰器定义工具时，框架必须获取该工具的描述（description）
"""

"""
Build with the Graph API
1.Define shared state:what data nodes share and how updates merge---定义state时不仅要考虑包含哪些字段，还要考虑字段更新规则
2.Choose control flow:(1)Sequence (2)Branch--add_conditional_edges() (3)Parallel---fan-in/fan-out---reducers:operator.add (4)Loop
3.Decide if you need Send or Command:
    1)Send:When you must run the same node once per item, each with its own input, and the item count is only known at runtime.
    2)Command:When one step must both update state and choose the next node, resume after an interrupt, or update state from a tool.
4.Configure nodes as needed:(1)RetryPolicy/timeout (2)Error handler/Graph-wide node defaults (3)Caching (4)Runtime context or config:State 管理流程中的数据，Runtime Context 提供本次运行所需的外部信息。
5.Visualize the graph
"""