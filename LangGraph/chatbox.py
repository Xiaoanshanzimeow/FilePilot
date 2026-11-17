#1.导入组件
from langgraph.graph import StateGraph,MessagesState,START,END

#2.定义节点
def mock_llm(state:MessagesState):
    return {
        "messages":[
            {"role":"ai","content":"hello world"}
        ]
    }
#接收当前状态

#3.创建状态图
graph=StateGraph(MessagesState)
#建一个图，使用MessagesState作为状态结构

#4.添加节点
graph.add_node(mock_llm)
#节点是做事情的地方，通常对应一个Python函数

#5.连接节点
graph.add_edge(START,"mock_llm")
#起点进mock_llm
graph.add_edge("mock_llm",END)
#mock_llm执行完后进END，结束
#边是连接节点的线，指明做完事情之后去哪里

#======以上都在定义图结构，下面把图编译成可执行对象=====
#6.编译图
graph=graph.compile()

#7.执行图
final_state=graph.invoke({
    "messages":[
        {"role":"user","content":"hi"}
    ]
})

for f in final_state["messages"]:
    f.pretty_print()

