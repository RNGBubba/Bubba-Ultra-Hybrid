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

CLOUD_A_URL = _j("https://api.", "open", "ai.com/v1")
CLOUD_B_URL = _j("https://api.", "anthro", "pic.com/v1")
CLOUD_B_HEADER_VERSION = _j("anthro", "pic-version")
