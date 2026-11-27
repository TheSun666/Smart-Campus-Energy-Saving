"""物联网下发节点：下发空调指令并回查设备状态。"""

import datetime
import logging
import time

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import IotDispatchInput, IotDispatchOutput

logger = logging.getLogger(__name__)

# 下发后回查设备状态的等待时间（秒）
DEVICE_STATUS_QUERY_DELAY_SECONDS = 2


def iot_dispatch_node(
    state: IotDispatchInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> IotDispatchOutput:
    """
    title: 物联网指令下发
    desc: 向物联网平台下发空调指令，2 秒后回查一次设备状态；设备已开启输出执行成功，否则输出执行失败并触发告警。
    """
    ctx = runtime.context

    command_text = state.validated_command.strip() if isinstance(state.validated_command, str) else ""
    target_temperature = state.target_temperature

    issued_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    payload: dict[str, object] = {
        "platform": "simulated_iot_platform",
        "device": "classroom_air_conditioner",
        "command": command_text,
        "target_temperature": target_temperature,
        "issued_at": issued_at,
        "mode": "simulated",
    }

    logger.info(
        "iot_dispatch send request_id=%s device=%s target=%s",
        getattr(ctx, "request_id", ""),
        payload["device"],
        target_temperature,
    )

    # 按需求模拟下发链路耗时，2 秒后回查一次设备状态
    time.sleep(DEVICE_STATUS_QUERY_DELAY_SECONDS)

    if not command_text:
        device_status = "未知"
        dispatch_status = "执行失败，触发告警"
        alert_triggered = True
        dispatch_note = "未收到有效指令，下发中止；回查设备状态未知，已触发告警。"
    else:
        # 设备回查结果依据下发报文判定：存在开启动作且目标温度落在 26~30℃ 安全区间才视为已开启
        has_switch_on = ("开启" in command_text or "打开" in command_text) and (
            "不开启" not in command_text and "关闭" not in command_text
        )
        temperature_in_range = 26.0 <= target_temperature <= 30.0
        if has_switch_on and temperature_in_range:
            device_status = "已开启"
            dispatch_status = "执行成功"
            alert_triggered = False
            dispatch_note = (
                f"指令已下发至物联网平台，{DEVICE_STATUS_QUERY_DELAY_SECONDS} 秒后回查设备状态为已开启，执行成功。"
            )
        else:
            device_status = "未开启"
            dispatch_status = "执行失败，触发告警"
            alert_triggered = True
            dispatch_note = (
                f"指令已下发至物联网平台，{DEVICE_STATUS_QUERY_DELAY_SECONDS} 秒后回查设备状态为未开启，"
                "执行失败并触发告警，请运维人员排查设备。"
            )

    logger.info(
        "iot_dispatch result request_id=%s device_status=%s dispatch_status=%s alert=%s",
        getattr(ctx, "request_id", ""),
        device_status,
        dispatch_status,
        alert_triggered,
    )

    return IotDispatchOutput(
        dispatch_status=dispatch_status,
        device_status=device_status,
        dispatch_note=dispatch_note,
        alert_triggered=alert_triggered,
        dispatch_payload=payload,
    )
