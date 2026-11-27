"""智慧校园节能工作流的状态定义。

包含：
- GlobalState：图全局过程状态
- GraphInput / GraphOutput：工作流整体出入参
- 各节点独立的 NodeInput / NodeOutput
"""

from typing import Any, Dict, List
from pydantic import BaseModel, Field


class GlobalState(BaseModel):
    """全局状态定义"""

    temperature: float = Field(default=0.0, description="当前教室温度，单位摄氏度")
    is_occupied: bool = Field(default=False, description="教室当前是否有人")
    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")
    reason: str = Field(default="", description="条件判断的说明理由")
    ac_command: str = Field(default="", description="大模型生成的原始空调控制指令")
    validated_command: str = Field(default="", description="经过温度安全校验后的最终指令")
    target_temperature: float = Field(default=0.0, description="校验后确定的空调目标温度")
    temperature_adjusted: bool = Field(default=False, description="目标温度是否被强制修正为 26℃")
    validation_note: str = Field(default="", description="指令校验的说明")
    dispatch_request_id: str = Field(default="", description="网关受理指令后返回的 request_id（ACK）")
    execution_status: str = Field(default="", description="执行结果：执行成功 / 部分成功 / 执行失败 / 状态未知")
    device_status: str = Field(default="", description="读取到的设备状态摘要")
    verification: Dict[str, Any] = Field(default_factory=dict, description="三项判据明细：设备状态、回路功率、轮询响应")
    dispatch_note: str = Field(default="", description="下发、回查与判定的说明")
    alert_triggered: bool = Field(default=False, description="是否触发设备异常告警")
    review_status: str = Field(default="", description="管理员审核状态：同意 / 驳回 / 待确认")
    approved: bool = Field(default=False, description="管理员是否已同意继续")
    review_comment: str = Field(default="", description="管理员审核说明")
    final_answer: str = Field(default="", description="工作流最终输出结果")


class GraphInput(BaseModel):
    """工作流的输入"""

    temperature: float = Field(..., description="当前教室温度，单位摄氏度")
    is_occupied: bool = Field(..., description="教室当前是否有人")


class GraphOutput(BaseModel):
    """工作流的输出"""

    final_answer: str = Field(..., description="最终结论文本")
    ac_command: str = Field(default="", description="大模型生成的原始空调指令")
    validated_command: str = Field(default="", description="校验后的最终空调指令")
    dispatch_request_id: str = Field(default="", description="网关受理指令后返回的 request_id")
    execution_status: str = Field(default="", description="执行结果：执行成功 / 部分成功 / 执行失败 / 状态未知")
    device_status: str = Field(default="", description="读取到的设备状态摘要")
    verification: Dict[str, Any] = Field(default_factory=dict, description="三项判据明细：设备状态、回路功率、轮询响应")
    dispatch_note: str = Field(default="", description="下发、回查与判定的说明")
    alert_triggered: bool = Field(default=False, description="是否触发设备异常告警")
    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")
    review_status: str = Field(default="", description="管理员审核状态：同意 / 驳回")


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

    ac_command: str = Field(..., description="大模型生成的原始空调控制指令")


class ValidateAcCommandInput(BaseModel):
    """空调指令校验节点的输入"""

    ac_command: str = Field(default="", description="上一个节点输出的空调指令")


class ValidateAcCommandOutput(BaseModel):
    """空调指令校验节点的输出"""

    validated_command: str = Field(..., description="校验后的最终空调指令")
    target_temperature: float = Field(default=0.0, description="校验后确定的空调目标温度")
    temperature_adjusted: bool = Field(default=False, description="目标温度是否被强制修正为 26℃")
    validation_note: str = Field(default="", description="校验说明")


class IotDispatchInput(BaseModel):
    """物联网下发节点的输入"""

    validated_command: str = Field(default="", description="校验后的最终空调指令")
    target_temperature: float = Field(default=0.0, description="空调目标温度")


class IotDispatchOutput(BaseModel):
    """物联网下发节点的输出"""

    dispatch_request_id: str = Field(default="", description="网关受理指令后返回的 request_id（ACK）")
    execution_status: str = Field(..., description="执行结果：执行成功 / 部分成功 / 执行失败 / 状态未知")
    device_status: str = Field(default="", description="读取到的设备状态摘要")
    verification: Dict[str, Any] = Field(default_factory=dict, description="三项判据明细：设备状态、回路功率、轮询响应")
    dispatch_note: str = Field(default="", description="下发、回查与判定的说明")
    alert_triggered: bool = Field(default=False, description="是否触发设备异常告警")


class ShouldDispatchIot(BaseModel):
    """审核后路由使用的输入"""

    approved: bool = Field(default=False, description="管理员是否同意下发指令")


class FinalResultInput(BaseModel):
    """结果汇总节点的输入"""

    decision: str = Field(default="", description="条件判断结果：满足条件 / 不满足条件")
    reason: str = Field(default="", description="条件判断的说明理由")
    ac_command: str = Field(default="", description="大模型生成的原始空调指令")
    validated_command: str = Field(default="", description="校验后的最终空调指令")
    validation_note: str = Field(default="", description="校验说明")
    review_status: str = Field(default="", description="管理员审核状态：同意 / 驳回")
    approved: bool = Field(default=False, description="管理员是否同意下发指令")
    review_comment: str = Field(default="", description="管理员审核说明")
    dispatch_request_id: str = Field(default="", description="网关受理指令后返回的 request_id")
    execution_status: str = Field(default="", description="执行结果：执行成功 / 部分成功 / 执行失败 / 状态未知")
    device_status: str = Field(default="", description="读取到的设备状态摘要")
    verification: Dict[str, Any] = Field(default_factory=dict, description="三项判据明细")
    dispatch_note: str = Field(default="", description="下发、回查与判定的说明")
    alert_triggered: bool = Field(default=False, description="是否触发设备异常告警")


class FinalResultOutput(BaseModel):
    """结果汇总节点的输出"""

    final_answer: str = Field(..., description="最终结论文本")


class HumanReviewInput(BaseModel):
    """人工审核节点的输入"""

    validated_command: str = Field(default="", description="待下发的空调指令")
    target_temperature: float = Field(default=0.0, description="指令中的目标温度")
    validation_note: str = Field(default="", description="指令校验说明")
    reason: str = Field(default="", description="开启空调的理由")


class HumanReviewOutput(BaseModel):
    """人工审核节点的输出"""

    review_status: str = Field(..., description="管理员审核状态：同意 / 驳回")
    approved: bool = Field(default=False, description="管理员是否同意下发指令")
    review_comment: str = Field(default="", description="管理员审核说明")
