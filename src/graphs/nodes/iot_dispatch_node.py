"""物联网下发节点：下发指令 -> 读设备状态 -> 读回路功率 -> 判定执行结果。"""

import logging
import time
from typing import Any, Dict, Optional

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import IotDispatchInput, IotDispatchOutput
from tools.simulated_device_platform import DeviceAPIError, SimulatedDevicePlatform

logger = logging.getLogger(__name__)

# 状态轮询次数与间隔
MAX_POLLS = 3
POLL_INTERVAL_SECONDS = 0.5

# 执行成功所需的回路有功功率阈值（W）
POWER_THRESHOLD_W = 150.0

# 设定温度允许偏差（℃）
SETPOINT_TOLERANCE = 0.5

# 执行结果枚举
STATUS_SUCCESS = "执行成功"
STATUS_PARTIAL = "部分成功"
STATUS_FAILED = "执行失败"
STATUS_UNKNOWN = "状态未知"


def _build_device_status(device_state: Optional[Dict[str, Any]]) -> str:
    """将设备状态字典转换为可读摘要。"""
    if not device_state:
        return "无响应"

    online = device_state.get("online")
    if online is not True:
        return "离线"

    fault_code = device_state.get("fault_code", "")
    if isinstance(fault_code, str) and fault_code.strip():
        return f"在线 · 故障({fault_code.strip()})"

    power = str(device_state.get("power", "unknown"))
    mode = str(device_state.get("mode", "unknown"))
    setpoint_raw = device_state.get("setpoint", 0.0)
    setpoint = float(setpoint_raw) if isinstance(setpoint_raw, (int, float)) else 0.0
    power_text = "已开启" if power == "on" else "已关闭"
    return f"在线 · {power_text} · {mode} · 设定 {setpoint:g}℃"


def iot_dispatch_node(
    state: IotDispatchInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> IotDispatchOutput:
    """
    title: 物联网指令下发
    desc: 下发空调指令并获取网关 ACK，随后读取设备真实状态与回路有功功率，按状态、功率、响应三项判据给出执行结果。
    """
    ctx = runtime.context
    request_id_ctx: str = str(getattr(ctx, "request_id", ""))

    command_text = state.validated_command.strip() if isinstance(state.validated_command, str) else ""
    target_temperature = float(state.target_temperature)

    # 判据明细：三项判据的原始数据与结论
    state_check: Dict[str, Any] = {
        "online": None,
        "power": None,
        "mode": None,
        "setpoint": None,
        "fault_code": None,
        "expected_setpoint": target_temperature,
        "setpoint_diff": None,
        "passed": False,
        "reason": "未读取到设备状态",
    }
    power_check: Dict[str, Any] = {
        "meter_w": None,
        "threshold_w": POWER_THRESHOLD_W,
        "passed": False,
        "reason": "未读取到回路功率",
    }
    response_check: Dict[str, Any] = {
        "max_polls": MAX_POLLS,
        "attempts": 0,
        "responded": False,
        "reason": "未开始轮询",
    }

    platform = SimulatedDevicePlatform()

    # 第一步：下发指令，拿到网关 ACK 的 request_id
    dispatch_request_id = ""
    try:
        dispatch_request_id = platform.send_command(command_text, target_temperature)
    except DeviceAPIError as exc:
        logger.warning("iot_dispatch send failed request_id=%s err=%s", request_id_ctx, exc)
        response_check["reason"] = "下发接口报错，未获得网关 ACK"
        return IotDispatchOutput(
            dispatch_request_id="",
            execution_status=STATUS_UNKNOWN,
            device_status="未知",
            verification={
                "state_check": state_check,
                "power_check": power_check,
                "response_check": response_check,
            },
            dispatch_note=f"（模拟设备平台）下发接口报错，无法确认指令是否受理：{exc}",
            alert_triggered=True,
        )

    logger.info(
        "iot_dispatch ack request_id=%s dispatch_request_id=%s scenario=%s",
        request_id_ctx,
        dispatch_request_id,
        platform.scenario,
    )

    # 第二步：读取设备真实状态（最多轮询 3 次）
    device_state: Optional[Dict[str, Any]] = None
    try:
        for attempt in range(1, MAX_POLLS + 1):
            response_check["attempts"] = attempt
            device_state = platform.read_device_state()
            if device_state is not None:
                response_check["responded"] = True
                response_check["reason"] = f"第 {attempt}/{MAX_POLLS} 次轮询收到设备状态"
                break
            if attempt < MAX_POLLS:
                time.sleep(POLL_INTERVAL_SECONDS)

        if device_state is None:
            response_check["reason"] = f"连续 {MAX_POLLS} 次轮询均无响应"
    except DeviceAPIError as exc:
        logger.warning("iot_dispatch read state failed request_id=%s err=%s", request_id_ctx, exc)
        response_check["reason"] = f"读取设备状态接口报错：{exc}"
        return IotDispatchOutput(
            dispatch_request_id=dispatch_request_id,
            execution_status=STATUS_UNKNOWN,
            device_status="未知",
            verification={
                "state_check": state_check,
                "power_check": power_check,
                "response_check": response_check,
            },
            dispatch_note=(
                "（模拟设备平台）网关已受理指令（request_id="
                f"{dispatch_request_id}），但读取设备状态接口报错，执行结果无法确认：{exc}"
            ),
            alert_triggered=True,
        )

    if device_state is not None:
        online = device_state.get("online")
        power = device_state.get("power")
        mode = device_state.get("mode")
        fault_code_raw = device_state.get("fault_code", "")
        fault_code = fault_code_raw.strip() if isinstance(fault_code_raw, str) else ""
        setpoint_raw = device_state.get("setpoint", 0.0)
        setpoint = float(setpoint_raw) if isinstance(setpoint_raw, (int, float)) else 0.0
        setpoint_diff = abs(setpoint - target_temperature)

        state_check.update(
            {
                "online": online,
                "power": power,
                "mode": mode,
                "setpoint": setpoint,
                "fault_code": fault_code,
                "setpoint_diff": round(setpoint_diff, 2),
            }
        )

    # 第三步：读取回路有功功率
    meter_w: Optional[float] = None
    if device_state is not None:
        try:
            meter_w = platform.read_meter_power()
            power_check["meter_w"] = meter_w
        except DeviceAPIError as exc:
            logger.warning("iot_dispatch read meter failed request_id=%s err=%s", request_id_ctx, exc)
            power_check["reason"] = f"读取回路功率接口报错：{exc}"
            return IotDispatchOutput(
                dispatch_request_id=dispatch_request_id,
                execution_status=STATUS_UNKNOWN,
                device_status=_build_device_status(device_state),
                verification={
                    "state_check": state_check,
                    "power_check": power_check,
                    "response_check": response_check,
                },
                dispatch_note=(
                    "（模拟设备平台）设备状态已读取成功，但读取回路有功功率接口报错，"
                    f"执行结果无法确认：{exc}"
                ),
                alert_triggered=True,
            )

    # 判定：无响应 / 离线 / 故障 -> 执行失败
    execution_status: str
    if device_state is None:
        execution_status = STATUS_FAILED
        state_check["reason"] = f"连续 {MAX_POLLS} 次轮询均无响应，无法获取设备状态"
        dispatch_note = (
            f"（模拟设备平台）网关已受理指令（request_id={dispatch_request_id}），"
            f"但连续 {MAX_POLLS} 次轮询设备均无响应，执行失败并触发告警。"
        )
    else:
        online = state_check.get("online")
        fault_code = str(state_check.get("fault_code") or "")
        expected_mode = "cooling"
        state_ok = (
            online is True
            and state_check.get("power") == "on"
            and state_check.get("mode") == expected_mode
            and isinstance(state_check.get("setpoint_diff"), float)
            and float(state_check["setpoint_diff"]) <= SETPOINT_TOLERANCE
            and not fault_code
        )

        if online is not True:
            state_check["reason"] = "设备离线，未执行指令"
        elif fault_code:
            state_check["reason"] = f"设备上报故障码 {fault_code}"
        elif state_check.get("power") != "on":
            state_check["reason"] = f"设备电源状态为 {state_check.get('power')}，未开启"
        elif state_check.get("mode") != expected_mode:
            state_check["reason"] = f"设备运行模式为 {state_check.get('mode')}，非制冷模式"
        elif state_check.get("setpoint_diff") is None or float(state_check["setpoint_diff"]) > SETPOINT_TOLERANCE:
            state_check["reason"] = (
                f"设定温度 {state_check.get('setpoint')}℃ 与目标 {target_temperature}℃ "
                f"偏差 {state_check.get('setpoint_diff')}℃ 超过 {SETPOINT_TOLERANCE}℃"
            )
        else:
            state_check["reason"] = "电源、模式、设定温度、故障码均符合指令要求"

        state_check["passed"] = state_ok

        power_ok = meter_w is not None and meter_w >= POWER_THRESHOLD_W
        power_check["passed"] = power_ok
        if meter_w is None:
            power_check["reason"] = "未读取到回路功率"
        elif power_ok:
            power_check["reason"] = f"回路有功功率 {meter_w:.1f}W ≥ {POWER_THRESHOLD_W:.0f}W，压缩机已启动"
        else:
            power_check["reason"] = (
                f"回路有功功率 {meter_w:.1f}W < {POWER_THRESHOLD_W:.0f}W，"
                "继电器吸合但压缩机未启动"
            )

        if online is not True:
            execution_status = STATUS_FAILED
            dispatch_note = (
                f"（模拟设备平台）指令已下发（request_id={dispatch_request_id}），"
                "回查设备离线，执行失败并触发告警。"
            )
        elif fault_code:
            execution_status = STATUS_FAILED
            dispatch_note = (
                f"（模拟设备平台）指令已下发（request_id={dispatch_request_id}），"
                f"设备上报故障码 {fault_code}，执行失败并触发告警。"
            )
        elif not state_ok:
            execution_status = STATUS_FAILED
            dispatch_note = (
                f"（模拟设备平台）指令已下发（request_id={dispatch_request_id}），"
                f"但设备状态与指令不符（{state_check.get('reason')}），执行失败并触发告警。"
            )
        elif power_ok:
            execution_status = STATUS_SUCCESS
            dispatch_note = (
                f"（模拟设备平台）指令已下发（request_id={dispatch_request_id}），"
                f"设备在线并已开启制冷，设定 {state_check.get('setpoint')}℃，"
                f"回路有功功率 {meter_w:.1f}W，执行成功。"
            )
        else:
            execution_status = STATUS_PARTIAL
            dispatch_note = (
                f"（模拟设备平台）指令已下发（request_id={dispatch_request_id}），"
                f"设备状态正确但回路有功功率仅 {meter_w:.1f}W（低于 {POWER_THRESHOLD_W:.0f}W），"
                "判定为部分成功：继电器已吸合，压缩机未启动，建议检查压缩机与启动电容。"
            )

    verification: Dict[str, Any] = {
        "state_check": state_check,
        "power_check": power_check,
        "response_check": response_check,
    }

    device_status = _build_device_status(device_state)
    alert_triggered = execution_status in (STATUS_FAILED, STATUS_UNKNOWN)

    logger.info(
        "iot_dispatch result request_id=%s dispatch_request_id=%s execution_status=%s device_status=%s meter_w=%s",
        request_id_ctx,
        dispatch_request_id,
        execution_status,
        device_status,
        meter_w,
    )

    return IotDispatchOutput(
        dispatch_request_id=dispatch_request_id,
        execution_status=execution_status,
        device_status=device_status,
        verification=verification,
        dispatch_note=dispatch_note,
        alert_triggered=alert_triggered,
    )
