"""人工审核节点：暂停流程，等待管理员确认。"""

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
    desc: 在最终结果输出前暂停流程，向管理员发送确认弹窗，等待管理员点击「同意」后再继续输出结果。
    """
    ctx = runtime.context

    review_request: dict[str, object] = {
        "type": "admin_confirmation",
        "title": "智慧校园节能 - 空调指令确认",
        "message": "请管理员确认是否继续输出本次空调控制结果。",
        "options": ["同意", "驳回"],
        "content": {
            "validated_command": state.validated_command,
            "dispatch_status": state.dispatch_status,
            "final_answer": state.final_answer,
        },
    }

    logger.info(
        "human_review suspend request_id=%s dispatch_status=%s",
        getattr(ctx, "request_id", ""),
        state.dispatch_status,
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
            review_comment="管理员已确认，继续输出最终结果。",
            final_answer=f"{state.final_answer}\n审核状态：管理员已同意，流程继续。",
        )

    review_status = "驳回" if raw_decision else "待确认"
    logger.info(
        "human_review not approved request_id=%s decision=%s",
        getattr(ctx, "request_id", ""),
        raw_decision or "无响应",
    )
    return HumanReviewOutput(
        review_status=review_status,
        approved=False,
        review_comment=f"管理员未同意（{raw_decision or '无响应'}），本次空调指令不予执行。",
        final_answer=(
            f"{state.final_answer}\n"
            f"审核状态：{review_status}，本次空调指令不予执行。"
        ),
    )
