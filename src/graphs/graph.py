"""智慧校园节能工作流的主图编排。

流程：
开始（温度 + 是否有人）
  -> 条件判断
       ├─ 满足条件 -> 大模型生成指令 -> 指令校验 -> 物联网下发与回查 -> 结果汇总 -> 管理员审核 -> 结束
       └─ 不满足条件 -> 结果汇总 -> 管理员审核 -> 结束
"""

from langgraph.graph import StateGraph, END

from graphs.state import (
    GlobalState,
    GraphInput,
    GraphOutput,
    ShouldOpenAc,
)
from graphs.nodes.judge_condition_node import judge_condition_node
from graphs.nodes.ac_command_node import ac_command_node
from graphs.nodes.validate_ac_command_node import validate_ac_command_node
from graphs.nodes.iot_dispatch_node import iot_dispatch_node
from graphs.nodes.final_result_node import final_result_node
from graphs.nodes.human_review_node import human_review_node


def should_open_ac(state: ShouldOpenAc) -> str:
    """
    title: 是否需要开空调
    desc: 根据条件判断节点的结果决定后续走向，满足条件则调用大模型生成指令，否则直接汇总结果。
    """
    if state.decision == "满足条件":
        return "生成空调指令"
    return "保持关闭"


builder = StateGraph(GlobalState, input_schema=GraphInput, output_schema=GraphOutput)

builder.add_node("judge_condition", judge_condition_node)
builder.add_node(
    "ac_command",
    ac_command_node,
    metadata={"type": "agent", "llm_cfg": "config/ac_command_llm_cfg.json"},
)
builder.add_node("validate_ac_command", validate_ac_command_node)
builder.add_node("iot_dispatch", iot_dispatch_node)
builder.add_node("final_result", final_result_node)
builder.add_node("human_review", human_review_node)

builder.set_entry_point("judge_condition")

builder.add_conditional_edges(
    source="judge_condition",
    path=should_open_ac,
    path_map={
        "生成空调指令": "ac_command",
        "保持关闭": "final_result",
    },
)

builder.add_edge("ac_command", "validate_ac_command")
builder.add_edge("validate_ac_command", "iot_dispatch")
builder.add_edge("iot_dispatch", "final_result")
builder.add_edge("final_result", "human_review")
builder.add_edge("human_review", END)

main_graph = builder.compile()
