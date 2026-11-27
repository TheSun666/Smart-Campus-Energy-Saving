"""条件判断节点：判断是否需要开启空调。"""

import logging

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import JudgeConditionInput, JudgeConditionOutput

logger = logging.getLogger(__name__)


def judge_condition_node(
    state: JudgeConditionInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> JudgeConditionOutput:
    """
    title: 节能条件判断
    desc: 判断当前温度是否大于 26 摄氏度且教室有人，满足则进入大模型生成空调指令，否则直接结束。
    """
    ctx = runtime.context

    temperature = state.temperature
    is_occupied = state.is_occupied

    logger.info(
        "judge_condition request_id=%s temperature=%s is_occupied=%s",
        getattr(ctx, "request_id", ""),
        temperature,
        is_occupied,
    )

    if temperature > 26.0 and is_occupied:
        reason = (
            f"当前教室温度 {temperature}℃ 已高于 26℃ 阈值，且教室内有人员，"
            "符合校园节能策略中的制冷开启条件。"
        )
        return JudgeConditionOutput(decision="满足条件", reason=reason)

    if not is_occupied:
        reason = (
            f"当前教室温度 {temperature}℃，但教室无人，"
            "按节能策略不开启空调，避免无效能耗。"
        )
        return JudgeConditionOutput(decision="不满足条件", reason=reason)

    reason = (
        f"当前教室温度 {temperature}℃，未超过 26℃ 阈值，"
        "按节能策略保持空调关闭，优先利用自然通风。"
    )
    return JudgeConditionOutput(decision="不满足条件", reason=reason)
