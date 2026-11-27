# 智慧校园节能工作流

## 项目概述

- **名称**: 智慧校园节能
- **功能**: 根据教室温度与人员情况判断是否开启空调，满足条件时由大模型生成指令，经温度安全校验、物联网下发与回查后汇总结果，最终由管理员人工审核放行。

## 节点清单

| 节点名 | 文件位置 | 类型 | 功能描述 | 配置文件 |
|-------|---------|------|---------|---------|
| judge_condition | `src/graphs/nodes/judge_condition_node.py` | task | 判断温度 > 26℃ 且教室有人，输出满足/不满足条件 | - |
| ac_command | `src/graphs/nodes/ac_command_node.py` | agent | 调用大模型生成开空调指令 | `config/ac_command_llm_cfg.json` |
| validate_ac_command | `src/graphs/nodes/validate_ac_command_node.py` | task | 校验指令中的目标温度，越界（<26℃ 或 >30℃）强制改为 26℃ | - |
| iot_dispatch | `src/graphs/nodes/iot_dispatch_node.py` | task | 下发指令至物联网平台，2 秒后回查设备状态，输出执行成功/失败并触发告警 | - |
| final_result | `src/graphs/nodes/final_result_node.py` | task | 汇总判断、校验、下发结果，生成最终结论 | - |
| human_review | `src/graphs/nodes/human_review_node.py` | task | 暂停流程（interrupt），等待管理员点击「同意」后继续 | - |

**类型说明**: task(task节点) / agent(大模型) / condition(条件分支) / looparray(列表循环) / loopcond(条件循环)

## 子图清单

| 子图名 | 文件位置 | 功能描述 | 被调用节点 |
|-------|---------|------|---------|
| 无 | - | - | - |

## 图结构

```
开始(GraphInput: temperature, is_occupied)
  -> judge_condition
       ├─ 满足条件 -> ac_command(agent)
       │                -> validate_ac_command
       │                -> iot_dispatch
       │                -> final_result
       │                -> human_review -> END
       └─ 不满足条件 -> final_result -> human_review -> END
```

## 关键实现说明

### 1. 指令校验（validate_ac_command）
- 温度识别：同时支持「目标温度 28」「28℃」「28°C」「28度」等写法。
- 安全区间：`[26, 30]`；低于 26 或高于 30 一律强制改为 `26`。
- 未识别到温度：在原指令后追加「已按节能策略锁定目标温度 26℃」。
- 输出：`validated_command`、`target_temperature`、`temperature_adjusted`、`validation_note`。

### 2. 物联网下发（iot_dispatch）
- 构造下发报文 `dispatch_payload`（设备、指令、目标温度、下发时间）。
- `time.sleep(2)` 模拟下发链路耗时后回查一次设备状态。
- 判定为「已开启」需同时满足：指令含开启动作、目标温度在 26~30℃ 区间。
- 已开启 → `执行成功`；否则 → `执行失败，触发告警`，`alert_triggered=True`。
- **注意**：当前环境没有真实物联网平台集成，按需求以模拟链路（`mode=simulated`）实现，接入真实平台时替换本节点内部的下发与回查逻辑即可。

### 3. 人工审核（human_review）
- 使用 LangGraph `interrupt()` 暂停流程，返回确认弹窗载荷（标题、选项、待确认内容）。
- 恢复方式：`graph.invoke(Command(resume="同意"), config)`；仅在带 checkpointer 的运行时可用。
- 同意 → `review_status=同意`；驳回 → `review_status=驳回`，最终结论标注「本次空调指令不予执行」。

## 技能使用

- 节点 `ac_command` 使用技能：大语言模型（`coze_coding_dev_sdk.LLMClient`）

## 状态定义

- 全局状态与出入参：`src/graphs/state.py`
- 工作流入参 `GraphInput`：temperature（float）、is_occupied（bool）
- 工作流出参 `GraphOutput`：final_answer、ac_command、validated_command、dispatch_status、decision、review_status

## 测试

```bash
# 满足条件：温度 30℃ + 有人（会停在人工审核）
# params: {"temperature": 30, "is_occupied": true}

# 不满足条件：温度 24℃ + 有人
# params: {"temperature": 24, "is_occupied": true}

# 不满足条件：温度 30℃ + 无人
# params: {"temperature": 30, "is_occupied": false}
```

人工审核恢复（本地带 checkpointer 验证）：

```python
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from graphs.graph import builder

graph = builder.compile(checkpointer=MemorySaver())
cfg = {"configurable": {"thread_id": "t1"}}
graph.invoke({"temperature": 31, "is_occupied": True}, cfg)   # 停在人工审核
graph.invoke(Command(resume="同意"), cfg)                      # 继续到结束
```
