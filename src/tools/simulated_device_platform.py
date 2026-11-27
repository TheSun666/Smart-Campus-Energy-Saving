"""模拟物联网设备平台（无真实设备平台时的联调用代码节点）。

职责：模拟网关与设备的真实交互链路，供 `iot_dispatch_node` 按「下发 -> 读设备状态 -> 读回路功率」三步调用。
真实环境接入时，用同签名的真实平台客户端替换本模块即可，调用方与判定逻辑无需改动。

场景通过环境变量 `SIM_DEVICE_SCENARIO` 切换，默认 `normal`：
- normal          设备正常执行（状态正确、功率 850W）
- relay_only      继电器吸合但压缩机未启动（状态正确、功率 85W）
- setpoint_drift  设备设定温度与目标偏差 2℃
- offline         设备离线
- fault           设备上报故障码 E03
- timeout         连续轮询均无响应
- api_error       读取接口报错

注意：设备是否开启、功率多少，全部由本模拟平台以「设备侧数据」形式给出，
调用方只读取这些字段做判定，不解析指令文本。
"""

import os
import time
import uuid
from typing import Any, Dict, Optional

# 模拟网关/设备的接口耗时（秒）
SIMULATED_LATENCY_SECONDS = 0.3

# 默认场景
DEFAULT_SCENARIO = "normal"

# 全部可用场景
SUPPORTED_SCENARIOS = (
    "normal",
    "relay_only",
    "setpoint_drift",
    "offline",
    "fault",
    "timeout",
    "api_error",
)


class DeviceAPIError(RuntimeError):
    """设备平台接口调用异常。"""


class SimulatedDevicePlatform:
    """模拟设备平台客户端。"""

    def __init__(self, scenario: Optional[str] = None) -> None:
        raw_scenario = scenario
        if raw_scenario is None:
            raw_scenario = os.getenv("SIM_DEVICE_SCENARIO", "")
        scenario_name = (raw_scenario or DEFAULT_SCENARIO).strip().lower()
        if scenario_name not in SUPPORTED_SCENARIOS:
            scenario_name = DEFAULT_SCENARIO
        self.scenario: str = scenario_name
        self._target_temperature: float = 0.0
        self._request_id: str = ""

    @property
    def is_simulated(self) -> bool:
        """是否为模拟平台（真实平台替换本模块后返回 False）。"""
        return True

    def send_command(self, command: str, target_temperature: float) -> str:
        """下发指令，返回网关受理 ACK 的 request_id。"""
        time.sleep(SIMULATED_LATENCY_SECONDS)
        if self.scenario == "api_error":
            raise DeviceAPIError("模拟：网关接口异常，下发未获得 ACK")
        self._target_temperature = target_temperature
        self._request_id = f"sim-req-{uuid.uuid4().hex[:12]}"
        return self._request_id

    def read_device_state(self) -> Optional[Dict[str, Any]]:
        """读取设备真实状态；返回 None 表示本次轮询无响应。"""
        time.sleep(SIMULATED_LATENCY_SECONDS)
        if self.scenario == "api_error":
            raise DeviceAPIError("模拟：读取设备状态接口异常")
        if self.scenario == "timeout":
            return None

        target = self._target_temperature

        if self.scenario == "offline":
            return {
                "online": False,
                "power": "off",
                "mode": "unknown",
                "setpoint": 0.0,
                "fault_code": "",
            }

        if self.scenario == "fault":
            return {
                "online": True,
                "power": "on",
                "mode": "cooling",
                "setpoint": target,
                "fault_code": "E03",
            }

        if self.scenario == "setpoint_drift":
            return {
                "online": True,
                "power": "on",
                "mode": "cooling",
                "setpoint": round(target + 2.0, 1),
                "fault_code": "",
            }

        return {
            "online": True,
            "power": "on",
            "mode": "cooling",
            "setpoint": target,
            "fault_code": "",
        }

    def read_meter_power(self) -> float:
        """读取回路有功功率（W）。"""
        time.sleep(SIMULATED_LATENCY_SECONDS)
        if self.scenario == "api_error":
            raise DeviceAPIError("模拟：读取回路功率接口异常")

        if self.scenario == "offline":
            return 0.0
        if self.scenario == "relay_only":
            return 85.0
        return 850.0
