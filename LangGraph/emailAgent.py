"""
Thinking in the Graph API
1.Map out your workflow as discrete steps
  - 基本确定节点
2.Identify what each step needs to do
  - static context/dynamic context
3.Design your state
  - 需要跨节点保留的数据：考虑放进 State。能够从已有数据轻松推导的数据：通常不必放进 State。
  - state只保留原始数据，节点内按需组织prompt
  - 定义state时可能会引发定义其他数据类型
4.Build your nodes
  - 考虑节点可能出现的错误及应对方式
  - 实现节点函数
    - 如果节点只负责更新 State，可以返回普通字典。
    - 如果节点还要决定下一步，可以返回 Command。
    - 如果节点需要等待外部人工输入，可以使用 interrupt()。
5.Wire it together
"""


#3.
from typing import TypedDict,Literal

#定义邮件分类结果的结构
class EmailClassification(TypedDict):
    intent: Literal["question","bug","billing","feature","complex"]
    urgency: Literal["low","medium","high","critical"]

#定义整个Agent的状态
class EmailState(TypedDict):
    email_content: str
    sender_email: str
    email_id: str

    classification: EmailClassification | None
    search_results: list[str] | None
    draft_response: str | None

#4.
from typing import Literal
from langgraph.graph import END
from langgraph.types import Command,interrupt

##读取邮件
def read_email(state:EmailState)->dict:
    """Parse and normalize the incoming email."""
    return {}

##分类
def classify_intent(state:EmailState)->Command[Literal["search_documentation","bug_tracking","draft_response"]]:
    """返回一个Command，声明可以跳转到三个节点"""
    ##不调LLM
    lowered=state["email_content"].lower()
    if "charged" in lowered or "billing" in lowered:
        classification={
            "intent":"billing",
            "urgency":"high",
            "topic":"billing",
            "summary":"Customer reports a billing problem"
        }
    elif "crash" in lowered or "bug" in lowered:
        classification = {
            "intent": "bug",
            "urgency": "medium",
            "topic": "product bug",
            "summary": "Customer reports a bug",
        }

    else:
        classification = {
            "intent": "question",
            "urgency": "low",
            "topic": "general",
            "summary": "Customer question",
        }
    
    if classification["intent"] in ("question","feature"):
        goto="search_documentation"
    elif classification["intent"]=="bug":
        goto="bug_tracking"
    else:
        goto="draft_response"

    return Command(
        update={"classification":classification},
        goto=goto
    )

#搜索文档
def search_documentation(state:EmailState)->Command[Literal["draft_response"]]:
    """Search knowledge base for relevant information."""
    classification=state.get("classification") or {}
    topic=classification.get("topic","general")
    ##搜索
    return Command(
        update={
            "search_results":[f"Docs related to {topic}"]
        },
        goto="draft_response"
    )

#创建bug清单
def bug_tracking(state: EmailState,) -> Command[Literal["draft_response"]]:

    ticket_id = "BUG-12345"

    return Command(
        update={
            "search_results": [
                f"Bug ticket {ticket_id} created"
            ]
        },
        goto="draft_response",
    )

#起草回复
def draft_response(state:EmailState)->Command[Literal["human_review","send_reply"]]:
    classification=state.get("classification") or {}
    context=state.get("search_results") or []

    draft=f"Thanks for your email about {classification.get('topic','your request')}."

    if context:
        draft+=f"context:{context[0]}"

    need_review=(
        classification.get("intent") in ("billing","complex") or  classification.get("urgency") in ("high","critical")
    )

    goto="human_review" if need_review else "send_reply"

    return Command(
        update={"draft_response":draft},
        goto=goto
    )

#人工审核
def human_review(state:EmailState)->Command[Literal["send_reply",END]]:
    classification=state.get("classification") or {}    

    ##当 Graph 执行到 interrupt() 时，会暂停运行，并把这些信息交给外部调用方。
    human_decision=interrupt(
        {
            "email_id":state.get("email_id",""),
            "original_email":state.get("email_content",""),
            "draft_response":state.get("draft_response",""),
            "urgency":classification.get("urgency"),
            "intent":classification.get("intent"),
            "action":"Please review and approve/edit this response"
        }
    )

    ###人工同意
    if human_decision.get("approved"):
        return Command(
            update={
                "draft_response":human_decision.get("edited_response") or state.get("draft_response",""),
            },
            goto="send_reply"
        )

    ###人工拒绝---不发邮件
    return Command(
        update={},
        goto=END
    )
"""
interrupt() 只做一件事：检查“这次执行有没有人给我一个返回值”。
有 → 返回它，继续跑；没有 → 停。它不检查返回值长什么样，也不会因为“返回值缺字段”就重新停。
"""

#发送邮件
def send_reply(state:EmailState)->dict:
    """Send the email response."""
    ##占位
    return {}

#5.
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END,START,StateGraph
from langgraph.types import RetryPolicy

workflow=StateGraph(EmailState)

workflow.add_node("read_email",read_email)
workflow.add_node("classify_intent",classify_intent)
workflow.add_node("search_documentation",search_documentation,retry_policy=RetryPolicy(max_attempts=3))
workflow.add_node("bug_tracking",bug_tracking,retry_policy=RetryPolicy(max_attempts=3))
workflow.add_node("draft_response",draft_response)
workflow.add_node("human_review",human_review)
workflow.add_node("send_reply",send_reply)

workflow.add_edge(START,"read_email")
workflow.add_edge("read_email","classify_intent")
workflow.add_edge("send_reply",END)
###其他边在内部command里

##持久化操作---保存 Graph 执行过程中的状态和检查点
checkpointer=InMemorySaver() #将检查点保存在内存中

app=workflow.compile(checkpointer=checkpointer)

#======================实际运行==========================
##给这次工作流运行指定一个线程 ID。因为我们要用 Checkpointer 保存和恢复工作流状态
config={
    "configurable":{
        "thread_id":"cunstom_123"
    }
}

result=app.invoke(
    {
        "email_content":"I was charged twice for my subscription! This is urgent!",
        "sender_email":"customer@example.com",
        "email_id":"emial_123"
    },
    config
)
###第一次invoke会暂停在这里

app.invoke(
    Command(
        resume={
            "approved":True,
            "edited_response": "We sincerely apologize for the double charge. I've initiated an immediate refund...",
        } #向之前暂停的工作流提供恢复所需的数据。
    ),
    config
)
##恢复执行时，包含 interrupt() 的那个节点会从头重新执行。当它再次执行到：human_decision = interrupt(...),LangGraph 会把刚才传入的 resume 数据返回给 human_decision。
"""
读邮件内容、判断类型、起草、人工、发邮件
其中人工包含：
    human_review → interrupt()
    工作流暂停，Checkpointer 保存检查点，等待人工输入。
    第二次调用 app.invoke(Command(resume=...), config)
    使用相同的 thread_id 恢复工作流，人工审核结果传回 interrupt()。
"""