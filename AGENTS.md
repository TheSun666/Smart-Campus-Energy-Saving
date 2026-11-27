# 智慧校园节能工作流

## 项目概述

- **名称**: 智慧校园节能
- **功能**: 根据教室温度与人员情况判断是否开启空调，满足条件时由大模型生成指令并经温度安全校验，**下发前由管理员人工审核**，同意后向物联网平台下发，再读取设备真实状态与回路功率判定执行结果，最后汇总输出。

## 节点清单

| 节点名 | 文件位置 | 类型 | 功能描述 | 配置文件 |
|-------|---------|------|---------|---------|
| judge_condition | `src/graphs/nodes/judge_condition_node.py` | task | 判断温度 > 26℃ 且教室有人，输出满足/不满足条件 | - |
| ac_command | `src/graphs/nodes/ac_command_node.py` | agent | 调用大模型生成开空调指令 | `config/ac_command_llm_cfg.json` |
| validate_ac_command | `src/graphs/nodes/validate_ac_command_node.py` | task | 校验目标温度，越界（<26℃ 或 >30℃）强制改为 26℃ | - |
| human_review | `src/graphs/nodes/human_review_node.py` | task | **下发前**暂停流程（interrupt），管理员同意才放行 | - |
| iot_dispatch | `src/graphs/nodes/iot_dispatch_node.py` | task | 下发取 ACK → 读设备状态 → 读回路功率 → 判定执行结果 | - |
| final_result | `src/graphs/nodes/final_result_node.py` | task | 按审核与执行结果汇总最终结论 | - |

**类型说明**: task(task节点) / agent(大模型) / condition(条件分支) / looparray(列表循环) / loopcond(条件循环)

## 图结构（当前顺序）

```
开始(GraphInput: temperature, is_occupied)
  -> judge_condition
       ├─ 满足条件 -> ac_command(agent)
       │                -> validate_ac_command
       │                -> human_review ─┬─ 同意执行 -> iot_dispatch -> final_result -> END
       │                                 └─ 驳回归档 -> final_result -> END（不触碰设备）
       └─ 不满足条件 -> final_result -> END
```

**关键约束**：`iot_dispatch` 是唯一会写设备的节点，其唯一入边来自 `human_review` 的「同意」分支，因此驳回路径在拓扑上不可能触达设备。

## 节点出入参

| 节点 | 输入字段 | 输出字段 |
|---|---|---|
| judge_condition | temperature, is_occupied | decision, reason |
| ac_command | temperature, is_occupied, reason | ac_command |
| validate_ac_command | ac_command | validated_command, target_temperature, temperature_adjusted, validation_note |
| human_review | validated_command, target_temperature, validation_note, reason | review_status, approved, review_comment |
| iot_dispatch | validated_command, target_temperature | dispatch_request_id, execution_status, device_status, verification, dispatch_note, alert_triggered |
| final_result | decision、reason、ac_command、validated_command、validation_note、review_status、approved、review_comment、dispatch_request_id、execution_status、device_status、verification、dispatch_note、alert_triggered | final_answer |

## 关键实现说明

### 1. 指令校验（validate_ac_command）
- 温度识别：支持「目标温度 28」「28℃」「28°C」「28度」等写法。
- 安全区间：`[26, 30]`；低于 26 或高于 30 一律强制改为 `26`。
- 未识别到温度：在原指令后追加「已按节能策略锁定目标温度 26℃」。

### 2. 人工审核（human_review）
- 使用 LangGraph `interrupt()` 在**下发前**暂停，提示文案："以下空调指令尚未下发，是否执行？"
- 展示四项：待下发指令、目标温度、校验说明、开启理由。
- 只输出 3 个字段：`review_status`、`approved`、`review_comment`。
- 恢复方式：`graph.invoke(Command(resume="同意"), config)`（需带 checkpointer）。
- 驳回 → 直接进入 `final_result`，设备不执行任何动作。

### 3. 物联网下发（iot_dispatch）
三步执行，**判定基于设备侧数据，不解析指令文本**：

1. `send_command()` 下发指令，拿到网关 ACK 的 `request_id`。
2. `read_device_state()` 读取设备真实状态：`online`、`power`、`mode`、`setpoint`、`fault_code`；最多轮询 3 次，间隔 0.5s。
3. `read_meter_power()` 读取回路有功功率 `meter_w`。

判定规则：

| 条件 | execution_status |
|---|---|
| 读状态接口报错 | 状态未知 |
| 离线 / 有故障码 / 3 次轮询均无响应 / 状态与指令不符 | 执行失败 |
| 状态正确（power=on、mode=cooling、setpoint 偏差 ≤ 0.5℃、无故障码）且 meter_w ≥ 150W | 执行成功 |
| 状态正确但 meter_w < 150W | 部分成功 |

- `alert_triggered`：`执行失败` / `状态未知` 为 True，`执行成功` / `部分成功` 为 False。
- `verification` 结构：`state_check`（设备状态判据）、`power_check`（功率判据）、`response_check`（轮询响应判据）。

### 4. 模拟设备平台（`src/tools/simulated_device_platform.py`）
- 当前环境无真实设备平台，使用该代码模块模拟网关与设备。
- 所有模拟数据在 `dispatch_note` 中标注「（模拟设备平台）」。
- 场景通过环境变量 `SIM_DEVICE_SCENARIO` 切换（默认 `normal`）：

| 场景 | 设备表现 | 期望结果 |
|---|---|---|
| normal | 状态正确，850W | 执行成功 |
| relay_only | 状态正确，85W | 部分成功 |
| setpoint_drift | 设定温度偏差 2℃ | 执行失败 |
| offline | 设备离线 | 执行失败 |
| fault | 故障码 E03 | 执行失败 |
| timeout | 3 次轮询无响应 | 执行失败 |
| api_error | 接口报错 | 状态未知 |

- 接入真实平台时，用同签名的真实客户端替换本模块即可，节点与判定逻辑无需改动。

## 技能使用

- 节点 `ac_command` 使用技能：大语言模型（`coze_coding_dev_sdk.LLMClient`）

## 状态定义

- 全局状态与出入参：`src/graphs/state.py`
- 工作流入参 `GraphInput`：temperature（float）、is_occupied（bool）
- 工作流出参 `GraphOutput`：final_answer、ac_command、validated_command、dispatch_request_id、execution_status、device_status、verification、dispatch_note、alert_triggered、decision、review_status

## 测试

```bash
# 满足条件（会停在人工审核）
# params: {"temperature": 30, "is_occupied": true}

# 不满足条件：温度未超阈值
# params: {"temperature": 24, "is_occupied": true}

# 不满足条件：无人
# params: {"temperature": 30, "is_occupied": false}
```

审核恢复与场景切换（本地带 checkpointer 验证）：

```python
import os
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from graphs.graph import builder

os.environ["SIM_DEVICE_SCENARIO"] = "relay_only"  # 默认 normal
g = builder.compile(checkpointer=MemorySaver())
cfg = {"configurable": {"thread_id": "t1"}}
g.invoke({"temperature": 30, "is_occupied": True}, cfg)  # 停在 human_review
g.invoke(Command(resume="同意"), cfg)                     # -> iot_dispatch -> final_result
g.invoke(Command(resume="驳回"), cfg)                     # 另一 thread -> final_result
```
