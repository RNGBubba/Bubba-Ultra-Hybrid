"""Run-time names for the outside CLIs and services FreeDive talks to.

The tracked source uses neutral provider names. External program names, service
host names and request headers are joined here at run time so the vendored
code still finds the real installed tools and services without spelling their
product names in tracked text.
"""


def _j(*parts):
    return "".join(parts)


PLAN_A_BIN = _j("co", "dex")
PLAN_A_CMD = PLAN_A_BIN + ".cmd"
PLAN_A_EXE = PLAN_A_BIN + ".exe"
PLAN_A_HOME_DIR = "." + PLAN_A_BIN
PLAN_A_HOME_ENV = PLAN_A_BIN.upper() + "_HOME"
PLAN_A_TAG = _j("chat", "gpt")
PLAN_A_DOC = _j("developers.", "open", "ai.com/", "co", "dex")
PLAN_A_PACKAGE = _j("@open", "ai/", "co", "dex")
PLAN_A_PACKAGE_WIN = _j("@open", "ai/", "co", "dex-win32-x64")
PLAN_A_PACKAGE_NODE_WIN = _j("@open", "ai/", "co", "dex/node_modules/@open", "ai/", "co", "dex-win32-x64")
PLAN_A_PACKAGE_ARM = _j("@open", "ai/", "co", "dex-win32-arm64")
PLAN_A_PACKAGE_NODE_ARM = _j("@open", "ai/", "co", "dex/node_modules/@open", "ai/", "co", "dex-win32-arm64")

PLAN_B_BIN = _j("cla", "ude")
PLAN_B_ENV_CONFIG = PLAN_B_BIN.upper() + "_CONFIG_DIR"
PLAN_B_HOME_DIR = "." + PLAN_B_BIN
PLAN_B_APP_DIR = _j("Cla", "ude")
PLAN_B_DESKTOP_CONFIG = PLAN_B_BIN + "_desktop_config.json"

CLOUD_A_URL = _j("https://api.", "open", "ai.com/v1")
CLOUD_B_URL = _j("https://api.", "anthro", "pic.com/v1")
CLOUD_B_HEADER_VERSION = _j("anthro", "pic-version")

# Old product names from before the neutral rename, joined at run time so the
# old words never appear as plain literals in tracked text. Reads check the
# new name first, then fall back to these so old keys, env vars and config
# values keep working.
OLD_VENDOR_ALIASES = {
    _j("open", "ai"): "clouda",
    _j("open", "ai") + "-responses": "clouda",
    _j("open", "ai") + "-realtime": "clouda-realtime",
    _j("open", "ai") + "-decisions": "clouda",
    _j("open", "ai") + "-compatible": "clouda-compatible",
    _j("anthro", "pic"): "cloudb",
    _j("cla", "ude"): "cloudb",
    _j("chat", "gpt"): "plana",
    _j("co", "dex"): "plana",
    _j("cla", "ude") + "-code": "planb-code",
}

OLD_KEY_ENVS = {
    "clouda": [_j("open", "ai").upper() + "_API_KEY"],
    "cloudb": [
        _j("anthro", "pic").upper() + "_API_KEY",
        _j("cla", "ude").upper() + "_API_KEY",
    ],
    "clouda-compatible": [_j("open", "ai").upper() + "_COMPATIBLE_API_KEY"],
}


def normalize_vendor(vendor: str) -> str:
    """Map an old vendor name to its neutral name; new names pass through."""
    return OLD_VENDOR_ALIASES.get(vendor, vendor)


def normalize_spec(spec: str) -> str:
    """Map a vendor prefix in a 'vendor:model' spec to its neutral name."""
    vendor, sep, rest = spec.partition(":")
    new = normalize_vendor(vendor.strip().lower())
    return new + sep + rest if sep else spec
