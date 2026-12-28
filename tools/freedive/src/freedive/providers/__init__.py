"""Provider registry: "vendor:model" -> Provider instance (lazy imports)."""

from __future__ import annotations

import importlib
import inspect
from typing import Any

from .._neutral import OLD_VENDOR_ALIASES
from ..config import Config, split_spec
from .base import Frame, Message, Provider, ProviderError, StreamTiming, ToolSpec

__all__ = ["get_provider", "VENDORS", "Provider", "Message", "Frame", "ToolSpec", "StreamTiming", "ProviderError"]

# vendor alias -> module name inside freedive.providers
VENDORS: dict[str, str] = {
    "clouda": "clouda_responses",
    "clouda-responses": "clouda_responses",
    "clouda-realtime": "clouda_realtime",
    "realtime": "clouda_realtime",
    "cloudb": "cloudb",
    "planb": "cloudb",
    "gemini": "gemini",
    "google": "gemini",
    "gemini-live": "gemini_live",
    "gemini-computer-use": "gemini_computer_use",
    "openrouter": "openrouter",
    "deepseek": "deepseek",
    "vercel": "vercel",
    "clouda-compatible": "clouda_compatible",
    "ollama": "clouda_compatible",
    "lmstudio": "clouda_compatible",
    "vllm": "clouda_compatible",
    "plana": "plana",
    "planacli": "plana",
    "planb-code": "planb_code",
    "fake": "fake",
}
# Old vendor names (built at run time in _neutral) resolve to the same modules.
for _old_vendor, _new_vendor in OLD_VENDOR_ALIASES.items():
    VENDORS.setdefault(_old_vendor, VENDORS[_new_vendor])


def instantiate(module: Any, suffix: str, rest: str, config: Config, **extra: Any) -> Any:
    """Call module.create(rest, config) or fall back to a `*<suffix>` class."""
    create = getattr(module, "create", None)
    if callable(create):
        return create(rest, config, **extra) if extra else create(rest, config)
    for _, cls in inspect.getmembers(module, inspect.isclass):
        if cls.__module__ == module.__name__ and cls.__name__.endswith(suffix):
            params = inspect.signature(cls).parameters
            kwargs: dict[str, Any] = {}
            if "model" in params:
                kwargs["model"] = rest
            if "config" in params:
                kwargs["config"] = config
            kwargs.update({k: v for k, v in extra.items() if k in params})
            return cls(**kwargs)
    raise ValueError(f"{module.__name__} has no create() or *{suffix} class")


def get_provider(spec: str, config: Config | None = None) -> Provider:
    config = config or Config()
    vendor, model = split_spec(spec)
    mod_name = VENDORS.get(vendor)
    if mod_name is None:
        raise ValueError(f"unknown provider vendor {vendor!r}; known: {', '.join(sorted(VENDORS))}")
    if not model and vendor not in ("fake", "plana", "planacli", "planb-code"):  # = the CLI's default model
        raise ValueError(f"provider spec {spec!r} needs a model, e.g. {vendor}:<model>")
    try:
        module = importlib.import_module(f"{__name__}.{mod_name}")
    except ModuleNotFoundError as exc:
        raise ValueError(f"provider {vendor!r} is not available in this build ({exc.name})") from exc
    extra = {"vendor": vendor} if mod_name == "clouda_compatible" else {}
    return instantiate(module, "Provider", model, config, **extra)
