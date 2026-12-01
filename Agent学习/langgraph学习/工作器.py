import operator
from typing_extensions import TypedDict, Annotated
from pydantic import BaseModel, Field
from langgraph.types import Send
from langgraph.graph import StateGraph, START, END
from langchain.chat_models import init_chat_model
from langchain_core.messages import SystemMessage, HumanMessage
from dotenv import load_dotenv
from IPython.display import Image, display, Markdown

load_dotenv()
llm = init_chat_model("deepseek:deepseek-flash")

# ========== 定义章节结构化模型（planner输出用） ==========
class Section(BaseModel):
    name: str = Field(description="章节标题")
    description: str = Field(description="这个章节要写什么内容的简短描述")

class Sections(BaseModel):
    sections: list[Section] = Field(description="报告所有章节列表")

# 规划器：带结构化输出，输出章节列表
planner = llm.with_structured_output(Sections)

# ========== 全局状态 State ==========
class State(TypedDict):
    topic: str                          # 报告主题
    sections: list[Section]             # 编排器生成的章节计划
    completed_sections: Annotated[list, operator.add]  # ✅ 归约键：多个worker并行结果自动合并
    final_report: str                   # 最终合并后的报告

# ========== Worker 子状态（每个并行任务单独的状态） ==========
class WorkerState(TypedDict):
    section: Section
    completed_sections: Annotated[list, operator.add]

# ========== 节点 ==========
def orchestrator(state: State):
    """编排器：调用LLM生成报告章节规划"""
    report_sections = planner.invoke(
        [
            SystemMessage(content="Generate a plan for the report."),
            HumanMessage(content=f"Here is the report topic: {state['topic']}"),
        ]
    )
    return {"sections": report_sections.sections}


def llm_call(state: WorkerState):
    """Worker 节点：单独写一个章节，并行执行"""
    section_content = llm.invoke(
        [
            SystemMessage(
                content="Write a report section following the provided name and description. Include no preamble for each section. Use markdown formatting."
            ),
            HumanMessage(
                content=f"Here is the section name: {state['section'].name} and description: {state['section'].description}"
            ),
        ]
    )
    # 返回列表，依靠 operator.add 自动追加到 completed_sections
    return {"completed_sections": [section_content.content]}


def synthesizer(state: State):
    """汇总节点：等所有worker全部跑完，拼接所有章节"""
    completed_sections = state["completed_sections"]
    completed_report_sections = "\n\n---\n\n".join(completed_sections)
    return {"final_report": completed_report_sections}


# ========== 条件边：Send 生成并行任务 ==========
def assign_workers(state: State):
    """给每一个章节，都派发一个独立的 llm_call worker，并行执行"""
    return [Send("llm_call", {"section": s}) for s in state["sections"]]


# ========== 构建图 ==========
orchestrator_worker_builder = StateGraph(State)

orchestrator_worker_builder.add_node("orchestrator", orchestrator)
orchestrator_worker_builder.add_node("llm_call", llm_call)
orchestrator_worker_builder.add_node("synthesizer", synthesizer)

orchestrator_worker_builder.add_edge(START, "orchestrator")

# 核心：条件边返回Send列表，开启并行
orchestrator_worker_builder.add_conditional_edges(
    "orchestrator", assign_workers, ["llm_call"]
)
# 所有并行的 llm_call 全部完成后，才流向 synthesizer
orchestrator_worker_builder.add_edge("llm_call", "synthesizer")
orchestrator_worker_builder.add_edge("synthesizer", END)

orchestrator_worker = orchestrator_worker_builder.compile()

# 可视化
display(Image(orchestrator_worker.get_graph().draw_mermaid_png()))

# 执行
state = orchestrator_worker.invoke({"topic": "Create a report on LLM scaling laws"})
Markdown(state["final_report"])
