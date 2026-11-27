"""人工审核节点：下发前暂停流程，等待管理员确认。"""

import logging

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import HumanReviewInput, HumanReviewOutput

logger = logging.getLogger(__name__)

# 视为「同意」的返回值
_APPROVE_TOKENS = {"同意", "approve", "approved", "yes", "ok", "true", "1"}


def human_review_node(
    state: HumanReviewInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> HumanReviewOutput:
    """
    title: 管理员人工审核
    desc: 在指令下发前暂停流程，向管理员展示待下发指令、目标温度、校验说明与开启理由，等待管理员点击「同意」后才允许下发设备。
    """
    ctx = runtime.context

    target_temperature = state.target_temperature
    if target_temperature > 0:
        target_temperature_text = f"{target_temperature:.0f}℃"
    else:
        target_temperature_text = "未识别"

    review_request: dict[str, object] = {
        "type": "admin_confirmation",
        "title": "智慧校园节能 - 空调指令下发确认",
        "message": "以下空调指令尚未下发，是否执行？",
        "options": ["同意", "驳回"],
        "content": {
            "待下发指令": state.validated_command,
            "目标温度": target_temperature_text,
            "校验说明": state.validation_note,
            "开启理由": state.reason,
        },
    }

    logger.info(
        "human_review suspend before dispatch request_id=%s target=%s",
        getattr(ctx, "request_id", ""),
        target_temperature_text,
    )

    # 暂停流程，等待管理员确认；恢复时 interrupt 返回管理员的选择
    approval = interrupt(review_request)

    if isinstance(approval, str):
        raw_decision = approval.strip()
    elif approval is None:
        raw_decision = ""
    else:
        raw_decision = str(approval).strip()

    if raw_decision.lower() in _APPROVE_TOKENS:
        logger.info("human_review approved request_id=%s", getattr(ctx, "request_id", ""))
        return HumanReviewOutput(
            review_status="同意",
            approved=True,
            review_comment="管理员已同意，允许下发本次空调指令。",
        )

    logger.info(
        "human_review rejected request_id=%s decision=%s",
        getattr(ctx, "request_id", ""),
        raw_decision or "无响应",
    )
    return HumanReviewOutput(
        review_status="驳回",
        approved=False,
        review_comment=f"管理员驳回（{raw_decision or '无响应'}），本次指令不下发，设备不执行任何动作。",
    )
