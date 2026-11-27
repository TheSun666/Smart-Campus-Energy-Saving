"""智慧校园节能工作流的状态定义。

包含：
- GlobalState：图全局过程状态
- GraphInput / GraphOutput：工作流整体出入参
- 各节点独立的 NodeInput / NodeOutput
"""

from typing import Optional
from pydantic import BaseModel, Field


class GlobalState(BaseModel):
    """全局状态定义"""

    temperature: float = Field(default=0.0, description="当前教室温度，单位摄氏度")
    is_occupied: bool = Field(default=False, description="教室当前是否有人")
    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")
    reason: str = Field(default="", description="条件判断的说明理由")
    ac_command: str = Field(default="", description="大模型生成的空调控制指令，未触发时为空")
    final_answer: str = Field(default="", description="工作流最终输出结果")


class GraphInput(BaseModel):
    """工作流的输入"""

    temperature: float = Field(..., description="当前教室温度，单位摄氏度")
    is_occupied: bool = Field(..., description="教室当前是否有人")


class GraphOutput(BaseModel):
    """工作流的输出"""

    final_answer: str = Field(..., description="最终结论文本")
    ac_command: str = Field(default="", description="空调控制指令，未满足条件时为空")
    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")


class JudgeConditionInput(BaseModel):
    """条件判断节点的输入"""

    temperature: float = Field(..., description="当前教室温度，单位摄氏度")
    is_occupied: bool = Field(..., description="教室当前是否有人")


class JudgeConditionOutput(BaseModel):
    """条件判断节点的输出"""

    decision: str = Field(..., description="条件判断结果：满足条件 / 不满足条件")
    reason: str = Field(..., description="条件判断的说明理由")


class ShouldOpenAc(BaseModel):
    """条件分支路由使用的输入"""

    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")


class AcCommandInput(BaseModel):
    """空调指令生成节点的输入"""

    temperature: float = Field(..., description="当前教室温度，单位摄氏度")
    is_occupied: bool = Field(..., description="教室当前是否有人")
    reason: str = Field(default="", description="条件判断的说明理由")


class AcCommandOutput(BaseModel):
    """空调指令生成节点的输出"""

    ac_command: str = Field(..., description="大模型生成的空调控制指令")


class FinalResultInput(BaseModel):
    """结果汇总节点的输入"""

    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")
    reason: str = Field(default="", description="条件判断的说明理由")
    ac_command: str = Field(default="", description="空调控制指令，未触发时为空")


class FinalResultOutput(BaseModel):
    """结果汇总节点的输出"""

    final_answer: str = Field(..., description="最终结论文本")
