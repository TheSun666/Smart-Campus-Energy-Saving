"""大模型节点：生成开空调的控制指令。"""

import json
import logging
import os

from jinja2 import Template
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime

from coze_coding_dev_sdk import LLMClient
from coze_coding_utils.runtime_ctx.context import Context

from graphs.state import AcCommandInput, AcCommandOutput

logger = logging.getLogger(__name__)


def _content_to_text(content: object) -> str:
    """将大模型返回的 content 安全转换为纯文本。"""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text_value = item.get("text", "")
                if isinstance(text_value, str):
                    parts.append(text_value)
        return " ".join(parts).strip()
    if content is None:
        return ""
    return str(content)


def ac_command_node(
    state: AcCommandInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> AcCommandOutput:
    """
    title: 空调指令生成
    desc: 调用大语言模型，根据当前温度与人员情况生成清晰可执行的开启空调指令。
    integrations: 大语言模型
    """
    ctx = runtime.context

    cfg_path = os.path.join(
        os.getenv("COZE_WORKSPACE_PATH", ""),
        config["metadata"]["llm_cfg"],
    )
    with open(cfg_path, "r", encoding="utf-8") as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    up_tpl = Template(up)
    user_prompt_content = up_tpl.render(
        {
            "temperature": state.temperature,
            "is_occupied": state.is_occupied,
            "reason": state.reason,
        }
    )

    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content),
    ]

    client = LLMClient(ctx=ctx)
    response = client.invoke(
        messages=messages,
        model=llm_config.get("model", "doubao-seed-2-0-pro-260215"),
        temperature=float(llm_config.get("temperature", 0.3)),
        top_p=float(llm_config.get("top_p", 0.9)),
        max_completion_tokens=int(llm_config.get("max_completion_tokens", 1000)),
        thinking=str(llm_config.get("thinking", "disabled")),
    )

    ac_command = _content_to_text(response.content)

    logger.info(
        "ac_command generated request_id=%s length=%s",
        getattr(ctx, "request_id", ""),
        len(ac_command),
    )

    return AcCommandOutput(ac_command=ac_command)
