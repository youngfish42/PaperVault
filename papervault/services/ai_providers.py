"""Preset catalog for the multi-provider LLM layer.

PaperVault suggests keywords via an LLM call. To keep the surface area
small while still supporting most major vendors, we ship a *catalog* of
named presets. Each preset records three things the dispatcher needs:

* ``protocol`` — ``"openai-compatible"`` or ``"anthropic"``. Wire format,
  not vendor. (StepFun's ``step_plan`` endpoint is Anthropic Messages
  compatible even though StepFun isn't Anthropic.)
* ``base_url`` — vendor endpoint root, no trailing slash. Override per
  request in Settings or the API payload.
* ``model`` — default model id. Users override per request from the UI.

The shape deliberately matches what the Vue frontend will mirror under
``src/constants/aiProviders.ts``: same keys, same fields, so the FE can
fetch the catalog from ``GET /api/v1/ai/providers`` and render the same
dropdown without duplicating strings on each side.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Optional


PROTOCOL_OPENAI = "openai-compatible"
PROTOCOL_ANTHROPIC = "anthropic"


@dataclass(slots=True, frozen=True)
class ProviderPreset:
    key: str
    label: str
    protocol: str
    base_url: str
    model: str
    note: str
    env_key_var: str
    env_base_var: str
    env_model_var: str
    requires_max_tokens: bool = False
    # English display variants for the UI catalog. ``label`` / ``note``
    # stay in Chinese for wire backwards-compatibility; the frontend
    # picks ``label_en`` / ``note_en`` when the UI language is English.
    label_en: str = ""
    note_en: str = ""

    def as_dict(self) -> Dict[str, object]:
        return asdict(self)


_PRESETS: Dict[str, ProviderPreset] = {
    "openai": ProviderPreset(
        key="openai",
        label="OpenAI",
        protocol=PROTOCOL_OPENAI,
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        note="OpenAI 官方 Chat Completions 接口。也可改成 gpt-5-mini 等。",
        env_key_var="OPENAI_API_KEY",
        env_base_var="OPENAI_API_BASE",
        env_model_var="PAPERVAULT_OPENAI_MODEL",
        label_en="OpenAI",
        note_en="OpenAI's official Chat Completions API. A lighter model such as gpt-5-mini also works.",
    ),
    "deepseek": ProviderPreset(
        key="deepseek",
        label="DeepSeek",
        protocol=PROTOCOL_OPENAI,
        base_url="https://api.deepseek.com",
        model="deepseek-chat",
        note="DeepSeek 官方 OpenAI-compatible 接口。",
        env_key_var="DEEPSEEK_API_KEY",
        env_base_var="PAPERVAULT_DEEPSEEK_BASE_URL",
        env_model_var="PAPERVAULT_DEEPSEEK_MODEL",
        label_en="DeepSeek",
        note_en="DeepSeek's official OpenAI-compatible API.",
    ),
    "anthropic": ProviderPreset(
        key="anthropic",
        label="Anthropic Claude",
        protocol=PROTOCOL_ANTHROPIC,
        base_url="https://api.anthropic.com",
        model="claude-haiku-4-5",
        note="Anthropic Messages API。模型名按 Anthropic 控制台可用列表调整。",
        env_key_var="ANTHROPIC_API_KEY",
        env_base_var="ANTHROPIC_API_BASE",
        env_model_var="PAPERVAULT_ANTHROPIC_MODEL",
        requires_max_tokens=True,
        label_en="Anthropic Claude",
        note_en="Anthropic Messages API. Adjust the model id to whatever your Anthropic console offers.",
    ),
    "qwen": ProviderPreset(
        key="qwen",
        label="通义千问 / DashScope",
        protocol=PROTOCOL_OPENAI,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen-plus",
        note="阿里云百炼 OpenAI 兼容模式；国际站可改为 dashscope-intl 地址。",
        env_key_var="QWEN_API_KEY",
        env_base_var="QWEN_API_BASE",
        env_model_var="PAPERVAULT_QWEN_MODEL",
        label_en="Qwen / DashScope",
        note_en="Alibaba Cloud Model Studio (DashScope), OpenAI-compatible mode; use the dashscope-intl endpoint outside mainland China.",
    ),
    "glm": ProviderPreset(
        key="glm",
        label="智谱 GLM",
        protocol=PROTOCOL_OPENAI,
        base_url="https://open.bigmodel.cn/api/paas/v4",
        model="glm-4-flash",
        note="智谱 BigModel OpenAI-compatible 接口。",
        env_key_var="GLM_API_KEY",
        env_base_var="GLM_API_BASE",
        env_model_var="PAPERVAULT_GLM_MODEL",
        label_en="Zhipu GLM",
        note_en="Zhipu BigModel OpenAI-compatible API.",
    ),
    "stepfun": ProviderPreset(
        key="stepfun",
        label="阶跃星辰 StepFun",
        protocol=PROTOCOL_ANTHROPIC,
        base_url="https://api.stepfun.com/step_plan/v1",
        model="step-3.7-flash",
        note="StepFun 的 step_plan 端点是 Anthropic Messages API 兼容（不是 OpenAI）。",
        env_key_var="STEPFUN_API_KEY",
        env_base_var="STEPFUN_BASE_URL",
        env_model_var="PAPERVAULT_STEPFUN_MODEL",
        requires_max_tokens=True,
        label_en="StepFun",
        note_en="StepFun's step_plan endpoint is Anthropic Messages API compatible (not OpenAI).",
    ),
    "infron": ProviderPreset(
        key="infron",
        label="Infron",
        protocol=PROTOCOL_OPENAI,
        base_url="https://llm.onerouter.pro/v1",
        model="qwen/qwen3.6-plus",
        note="请选择支持 JSON 输出的对话模型，保留模型名中的供应商前缀。",
        env_key_var="INFRON_API_KEY",
        env_base_var="INFRON_API_BASE",
        env_model_var="PAPERVAULT_INFRON_MODEL",
        label_en="Infron",
        note_en="Choose a chat model with JSON output and keep the provider prefix in the model ID.",
    ),
    "custom": ProviderPreset(
        key="custom",
        label="自定义 / OpenAI 兼容",
        protocol=PROTOCOL_OPENAI,
        base_url="",
        model="",
        note="填写任何兼容 /chat/completions 或 /messages 的服务地址和模型名。",
        env_key_var="",
        env_base_var="",
        env_model_var="",
        label_en="Custom / OpenAI-compatible",
        note_en="Enter any service address and model name compatible with /chat/completions or /messages.",
    ),
}


def get_preset(key: Optional[str]) -> ProviderPreset:
    """Return the preset for ``key``, falling back to ``custom``."""

    if key and key in _PRESETS:
        return _PRESETS[key]
    return _PRESETS["custom"]


def get_all_presets() -> List[ProviderPreset]:
    """Return presets in a stable order (custom last) for UI dropdowns."""

    ordered_keys = [
        "openai", "deepseek", "anthropic", "qwen", "glm", "stepfun", "infron", "custom"
    ]
    return [_PRESETS[k] for k in ordered_keys]


def list_preset_keys() -> List[str]:
    return [p.key for p in get_all_presets()]
