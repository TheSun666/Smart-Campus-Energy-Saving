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
    desc: 按管理员审核结果汇总最终结论：同意则展示下发与设备状态，驳回则说明指令未下发、设备未动作。
    """
    ctx = runtime.context

    decision = state.decision
    reason = state.reason
    validated_command = state.validated_command or state.ac_command

    logger.info(
        "final_result request_id=%s decision=%s approved=%s dispatch_status=%s",
        getattr(ctx, "request_id", ""),
        decision,
        state.approved,
        state.dispatch_status,
    )

    if decision == "满足条件":
        lines: list[str] = [
            "【智慧校园节能 - 空调控制】",
            f"判断结果：{decision}",
            f"依据：{reason}",
        ]
        if state.validation_note:
            lines.append(f"指令校验：{state.validation_note}")
        lines.append(f"最终指令：{validated_command}")

        if state.approved:
            lines.append("审核结果：管理员已同意，指令已允许下发。")
            if state.dispatch_status:
                lines.append(f"下发结果：{state.dispatch_status}")
            if state.device_status:
                lines.append(f"设备状态：{state.device_status}")
            if state.alert_triggered:
                lines.append("告警提示：设备未按预期开启，请运维人员尽快排查。")
        else:
            lines.append("审核结果：管理员驳回，指令未下发。")
            lines.append("设备状态：未执行任何动作。")
            if state.review_comment:
                lines.append(f"审核说明：{state.review_comment}")

        final_answer = "\n".join(lines)
    else:
        final_answer = (
            f"【智慧校园节能 - 保持关闭】\n"
            f"判断结果：{decision}\n"
            f"依据：{reason}\n"
            "执行指令：不开启空调，继续保持节能运行。"
        )

    return FinalResultOutput(final_answer=final_answer)
