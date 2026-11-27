"""结果汇总节点：输出工作流最终结论。"""

import logging
from typing import Any, Dict, List

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import FinalResultInput, FinalResultOutput

logger = logging.getLogger(__name__)


def _format_bool(value: object) -> str:
    """布尔结论转中文。"""
    if value is True:
        return "通过"
    if value is False:
        return "未通过"
    return "未知"


def _format_verification(verification: Dict[str, Any]) -> str:
    """将三项判据明细格式化为一行可读文本。"""
    if not verification:
        return ""

    parts: List[str] = []

    state_check = verification.get("state_check")
    if isinstance(state_check, dict):
        power = state_check.get("power")
        mode = state_check.get("mode")
        setpoint = state_check.get("setpoint")
        setpoint_diff = state_check.get("setpoint_diff")
        fault_code = state_check.get("fault_code")
        state_reason = state_check.get("reason")
        setpoint_text = (
            f"{float(setpoint):g}℃" if isinstance(setpoint, (int, float)) else "未读取"
        )
        diff_text = (
            f"{float(setpoint_diff):g}℃"
            if isinstance(setpoint_diff, (int, float))
            else "未读取"
        )
        state_detail = (
            f"状态判据 {_format_bool(state_check.get('passed'))}"
            f"（online={state_check.get('online')}, power={power}, mode={mode}, "
            f"设定={setpoint_text}, 偏差={diff_text}, 故障码={fault_code or '无'}）"
        )
        if isinstance(state_reason, str) and state_reason:
            state_detail += f"：{state_reason}"
        parts.append(state_detail)

    power_check = verification.get("power_check")
    if isinstance(power_check, dict):
        meter_w = power_check.get("meter_w")
        threshold = power_check.get("threshold_w")
        meter_text = f"{meter_w:.1f}W" if isinstance(meter_w, (int, float)) else "未读取"
        parts.append(
            f"功率判据 {_format_bool(power_check.get('passed'))}"
            f"（meter_w={meter_text}, 阈值={threshold}W）"
        )

    response_check = verification.get("response_check")
    if isinstance(response_check, dict):
        parts.append(
            f"响应判据 {_format_bool(response_check.get('responded'))}"
            f"（轮询 {response_check.get('attempts')}/{response_check.get('max_polls')} 次）"
        )

    return "；".join(parts)


def final_result_node(
    state: FinalResultInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> FinalResultOutput:
    """
    title: 结果汇总
    desc: 按管理员审核结果汇总最终结论：同意则展示下发请求、执行结果与三项判据明细，驳回则说明指令未下发、设备未动作。
    """
    ctx = runtime.context

    decision = state.decision
    reason = state.reason
    validated_command = state.validated_command or state.ac_command

    logger.info(
        "final_result request_id=%s decision=%s approved=%s execution_status=%s",
        getattr(ctx, "request_id", ""),
        decision,
        state.approved,
        state.execution_status,
    )

    if decision == "满足条件":
        lines: List[str] = [
            "【智慧校园节能 - 空调控制】",
            f"判断结果：{decision}",
            f"依据：{reason}",
        ]
        if state.validation_note:
            lines.append(f"指令校验：{state.validation_note}")
        lines.append(f"最终指令：{validated_command}")

        if state.approved:
            lines.append("审核结果：管理员已同意，指令已允许下发。")
            if state.dispatch_request_id:
                lines.append(f"下发请求：{state.dispatch_request_id}（网关已受理）")
            if state.execution_status:
                lines.append(f"执行结果：{state.execution_status}")
            if state.device_status:
                lines.append(f"设备状态：{state.device_status}")
            detail = _format_verification(state.verification)
            if detail:
                lines.append(f"校验明细：{detail}")
            if state.dispatch_note:
                lines.append(f"下发说明：{state.dispatch_note}")
            if state.alert_triggered:
                lines.append("告警提示：设备未达到指令要求，请运维人员尽快排查。")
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
