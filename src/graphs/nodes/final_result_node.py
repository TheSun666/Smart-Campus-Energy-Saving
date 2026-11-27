"""结果汇总节点：输出工作流最终结论。"""

import logging

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import FinalResultInput, FinalResultOutput

logger = logging.getLogger(__name__)


def final_result_node(
    state: FinalResultInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> FinalResultOutput:
    """
    title: 结果汇总
    desc: 汇总条件判断结果与空调指令，生成最终可读结论；未满足条件时给出节能保持说明。
    """
    ctx = runtime.context

    decision = state.decision
    reason = state.reason
    ac_command = state.ac_command

    logger.info(
        "final_result request_id=%s decision=%s has_command=%s",
        getattr(ctx, "request_id", ""),
        decision,
        bool(ac_command),
    )

    if decision == "满足条件" and ac_command:
        final_answer = (
            f"【智慧校园节能 - 空调开启】\n"
            f"判断结果：{decision}\n"
            f"依据：{reason}\n"
            f"执行指令：{ac_command}"
        )
    elif decision == "满足条件":
        final_answer = (
            f"【智慧校园节能 - 空调开启】\n"
            f"判断结果：{decision}\n"
            f"依据：{reason}\n"
            "执行指令：已满足开启条件，但未生成有效指令，请人工确认设备状态。"
        )
    else:
        final_answer = (
            f"【智慧校园节能 - 保持关闭】\n"
            f"判断结果：{decision}\n"
            f"依据：{reason}\n"
            "执行指令：不开启空调，继续保持节能运行。"
        )

    return FinalResultOutput(final_answer=final_answer)
