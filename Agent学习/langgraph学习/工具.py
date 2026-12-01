from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.graph import MessagesState
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from typing import Literal
from IPython.display import Image, display

load_dotenv()

llm = init_chat_model("deepseek:deepseek-flash")

# 定义工具
@tool
def multiply(a: int, b: int) -> int:
    """Multiply a and b.
    Args:
        a: first int
        b: second int
    """
    return a * b

@tool
def add(a: int, b: int) -> int:
    """Adds a and b.
    Args:
        a: first int
        b: second int
    """
    return a + b

@tool
def divide(a: int, b: int) -> float:
    """Divide a and b.
    Args:
        a: first int
        b: second int
    """
    return a / b

tools = [add, multiply, divide]
tools_by_name = {tool.name: tool for tool in tools}
# 给LLM绑定工具能力
llm_with_tools = llm.bind_tools(tools)

# 节点：LLM 决策，决定要不要调用工具
def llm_call(state: MessagesState):
    return {
        "messages": [
            llm_with_tools.invoke(
                [
                    SystemMessage(
                        content="You are a helpful assistant tasked with performing arithmetic on a set of inputs."
                    )
                ] + state["messages"]
            )
        ]
    }

# 节点：执行工具（tool_node，环境）
def tool_node(state: MessagesState):
    result = []
    for tool_call in state["messages"][-1].tool_calls:
        tool = tools_by_name[tool_call["name"]]
        observation = tool.invoke(tool_call["args"])
        result.append(ToolMessage(content=str(observation), tool_call_id=tool_call["id"]))
    return {"messages": result}

# 条件路由：判断是否有工具调用
def should_continue(state: MessagesState) -> Literal["environment", END]:
    messages = state["messages"]
    last_message = messages[-1]
    if last_message.tool_calls:
        return "environment"
    return END

# 构建图
agent_builder = StateGraph(MessagesState)
agent_builder.add_node("llm_call", llm_call)
agent_builder.add_node("environment", tool_node)

agent_builder.add_edge(START, "llm_call")
agent_builder.add_conditional_edges(
    "llm_call",
    should_continue,
    {
        "environment": "environment",
        END: END
    }
)
# 工具执行完，回到LLM，形成循环
agent_builder.add_edge("environment", "llm_call")

agent = agent_builder.compile()

# 可视化，xray=True 可以看到内部工具调用细节
display(Image(agent.get_graph(xray=True).draw_mermaid_png()))

# 测试
messages = [HumanMessage(content="Add 3 and 4.")]
res = agent.invoke({"messages": messages})
for m in res["messages"]:
    m.pretty_print()
