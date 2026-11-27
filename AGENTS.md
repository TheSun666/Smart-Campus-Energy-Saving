# 智慧校园节能工作流

## 项目概述

- **名称**: 智慧校园节能
- **功能**: 根据教室温度与人员情况判断是否开启空调，满足条件时由大模型生成可执行的空调控制指令，否则保持节能关闭。

## 节点清单

| 节点名 | 文件位置 | 类型 | 功能描述 | 分支逻辑 | 配置文件 |
|-------|---------|------|---------|---------|---------|
| judge_condition | `src/graphs/nodes/judge_condition_node.py` | task | 判断温度 > 26℃ 且教室有人 | 满足条件 → ac_command；不满足条件 → final_result | - |
| ac_command | `src/graphs/nodes/ac_command_node.py` | agent | 调用大模型生成开空调指令 | - | `config/ac_command_llm_cfg.json` |
| final_result | `src/graphs/nodes/final_result_node.py` | task | 汇总判断结果与指令，输出最终结论 | - | - |

**类型说明**: task(task节点) / agent(大模型) / condition(条件分支) / looparray(列表循环) / loopcond(条件循环)

## 子图清单

| 子图名 | 文件位置 | 功能描述 | 被调用节点 |
|-------|---------|------|---------|
| 无 | - | - | - |

## 图结构

```
开始(GraphInput: temperature, is_occupied)
  -> judge_condition
       ├─ 满足条件 -> ac_command(agent) -> final_result -> END
       └─ 不满足条件 -> final_result -> END
```

## 技能使用

- 节点 `ac_command` 使用技能：大语言模型（coze_coding_dev_sdk.LLMClient）

## 状态定义

- 全局状态与出入参：`src/graphs/state.py`
- 工作流入参 `GraphInput`：temperature（float）、is_occupied（bool）
- 工作流出参 `GraphOutput`：final_answer、ac_command、decision

## 测试

```bash
# 满足条件用例
# params: {"temperature": 30, "is_occupied": true}

# 不满足条件用例（无人）
# params: {"temperature": 30, "is_occupied": false}
```
