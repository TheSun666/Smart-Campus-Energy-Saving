"""空调指令校验节点：校验并强制修正目标温度。"""

import logging
import re

from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import ValidateAcCommandInput, ValidateAcCommandOutput

logger = logging.getLogger(__name__)

# 目标温度下限与上限（摄氏度）
MIN_TARGET_TEMPERATURE = 26.0
MAX_TARGET_TEMPERATURE = 30.0
# 越界时强制修正到的温度
FORCED_TARGET_TEMPERATURE = 26.0

# 匹配两种写法：「目标温度 28」或「28℃ / 28度 / 28°C」
_TEMP_PATTERN = re.compile(
    r"(目标温度\s*[:：]?\s*)(\d+(?:\.\d+)?)"
    r"|(\d+(?:\.\d+)?)\s*(℃|°C|度)"
)


def _normalize_command(text: str) -> tuple[str, list[float]]:
    """将指令中越界的目标温度强制修正为 26℃，返回修正后文本与识别到的温度列表。"""
    found: list[float] = []

    def _replace(match: "re.Match[str]") -> str:
        prefixed_number = match.group(2)
        if prefixed_number is not None:
            prefix = match.group(1) or ""
            value = float(prefixed_number)
            found.append(value)
            new_number = (
                prefixed_number
                if MIN_TARGET_TEMPERATURE <= value <= MAX_TARGET_TEMPERATURE
                else "26"
            )
            return f"{prefix}{new_number}"

        suffixed_number = match.group(3)
        unit = match.group(4) or ""
        if suffixed_number is None:
            return match.group(0)
        value = float(suffixed_number)
        found.append(value)
        new_number = (
            suffixed_number
            if MIN_TARGET_TEMPERATURE <= value <= MAX_TARGET_TEMPERATURE
            else "26"
        )
        return f"{new_number}{unit}"

    return _TEMP_PATTERN.sub(_replace, text), found


def validate_ac_command_node(
    state: ValidateAcCommandInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> ValidateAcCommandOutput:
    """
    title: 空调指令校验
    desc: 校验上游输出的空调指令中的目标温度，若低于 26℃ 或高于 30℃ 则强制修正为 26℃，校验通过则原样放行。
    """
    ctx = runtime.context

    raw_command = state.ac_command
    command_text = raw_command.strip() if isinstance(raw_command, str) else ""
    if not command_text:
        logger.warning(
            "validate_ac_command empty input request_id=%s",
            getattr(ctx, "request_id", ""),
        )
        return ValidateAcCommandOutput(
            validated_command="开启空调，制冷模式，目标温度26℃，自动风速。",
            target_temperature=FORCED_TARGET_TEMPERATURE,
            temperature_adjusted=True,
            validation_note="上游未输出有效指令，已按节能策略生成默认指令并锁定目标温度 26℃。",
        )

    normalized_command, temperatures = _normalize_command(command_text)

    if not temperatures:
        logger.info(
            "validate_ac_command no temperature found request_id=%s",
            getattr(ctx, "request_id", ""),
        )
        return ValidateAcCommandOutput(
            validated_command=f"{command_text}；已按节能策略锁定目标温度 26℃。",
            target_temperature=FORCED_TARGET_TEMPERATURE,
            temperature_adjusted=True,
            validation_note="未在指令中识别到目标温度，已按节能策略补充并锁定目标温度 26℃。",
        )

    out_of_range = [
        value
        for value in temperatures
        if value < MIN_TARGET_TEMPERATURE or value > MAX_TARGET_TEMPERATURE
    ]

    if out_of_range:
        logger.info(
            "validate_ac_command adjusted request_id=%s original=%s adjusted_to=%s",
            getattr(ctx, "request_id", ""),
            out_of_range,
            FORCED_TARGET_TEMPERATURE,
        )
        return ValidateAcCommandOutput(
            validated_command=normalized_command,
            target_temperature=FORCED_TARGET_TEMPERATURE,
            temperature_adjusted=True,
            validation_note=(
                f"检测到目标温度 {out_of_range} 超出安全节能区间 "
                f"{MIN_TARGET_TEMPERATURE:.0f}~{MAX_TARGET_TEMPERATURE:.0f}℃，"
                f"已强制修正为 {FORCED_TARGET_TEMPERATURE:.0f}℃。"
            ),
        )

    valid_temperature = temperatures[-1]
    logger.info(
        "validate_ac_command passed request_id=%s target=%s",
        getattr(ctx, "request_id", ""),
        valid_temperature,
    )
    return ValidateAcCommandOutput(
        validated_command=command_text,
        target_temperature=valid_temperature,
        temperature_adjusted=False,
        validation_note=(
            f"目标温度 {valid_temperature:.0f}℃ 处于 "
            f"{MIN_TARGET_TEMPERATURE:.0f}~{MAX_TARGET_TEMPERATURE:.0f}℃ 安全区间，校验通过。"
        ),
    )
