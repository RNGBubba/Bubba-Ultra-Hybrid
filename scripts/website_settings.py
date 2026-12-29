#!/usr/bin/env python3
"""Pass 105: Settings catalog, validation, export/import and local server presets.

Settings live in the JSON files under config/. Every leaf value in those files
(except comment keys starting with "_" and the secret serving-auth.json) is one
row with a plain-word explanation, its config key, the file it lives in and a
validator. Saving or resetting writes the file back atomically.

Export prints all settings to one JSON object; import accepts that object and
returns a dry-run preview first (status change/same/error with reasons), then
applies only valid changes when asked.

Local server presets reuse the endpoint store from pass 103a. No API key is
required for a local server and a key is never logged.
"""
import copy
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from token_counter import default_usage_dir  # noqa: F401  (kept close to data paths)

SECTIONS = ("General", "Models", "Endpoints", "Chat", "Coding", "Agents", "Tools",
            "Memory", "Missions", "Benchmarks", "Fine-Tune", "Backups", "Advanced")
SKIP_FILES = {"serving-auth.json", "llama-swap.runtime.yaml", "computer-scope-defaults.json",
              "computer-scope-defaults-linux-macos.json"}
SKIP_KEYS = {"_comment", "_auto_merge_comment", "_memory_service_comment"}
ENUMS = {
    "defaultAcceptanceMode": ("ask", "ask_once", "auto"),
    "defaultThinkingMode": ("low", "medium", "high", "ultra", "bubba"),
    "reasoning": ("auto", "low", "medium", "high", "ultra", "bubba"),
}
POSITIVE_INT_KEYS = {
    "max_tool_rounds", "max_tokens", "max_history", "max_message_chars",
    "request_timeout_s", "chat_timeout_s", "writeRouteTimeoutS",
    "missionCallTimeoutS", "missionMaxSeconds", "missionSoftCapSteps",
    "missionHardCapSteps", "missionExtraSteps", "modelReadWindowLines",
    "maxSnippetChars", "modelSearchContextLines", "max_dataset_bytes",
    "context_min", "context_max", "default_context", "maxShotBytes",
    "screenshotMaxEdge", "maxTurns", "maxActionsPerTurn", "maxActionsInARow",
    "maxShotsPerChat", "maxTypeChars",
    "idleStopS", "helperTimeoutS", "callTimeoutS", "memory_service_stop_timeout_s",
    "memory_service_start_timeout_s", "memory_service_port",
    "max_notes", "max_links", "max_title_chars", "max_text_chars", "default_hops",
    "max_hops", "max_paths", "max_search_seeds", "max_workspaces",
    "max_steps_per_workspace", "port", "dry_run_step_delay_ms",
}
NONNEG_INT_KEYS = {
    "maxReadBytes", "maxWriteBytes", "maxContentFileBytes", "maxTreeEntries",
    "maxSearchHits", "maxFileSearchResults", "maxSnapshotBytes", "minFreeBytesReserve",
    "modelSearchMaxHits", "modelListMaxEntries", "gpu_min_free_mib",
    "ram_budget_max_pct", "ram_budget_default_pct", "idle_unload_seconds",
}
FLOAT_KEYS = {"ram_limit_gb", "cpu_pair_reserve_gb", "ram_safety_gb", "missionPollS",
              "monitor_poll_s", "minFreeBytesReserve"}
REQUIRED_STR_KEYS = {
    "name", "host", "static_dir", "data_dir", "log_file", "request_log", "database",
    "runs_subdir", "datasets_subdir", "models_dir", "default_target", "format",
}
# Pass 111: safe number ranges for the page number boxes and for validation.
RANGES = {
    "max_tokens": (1, 131072), "max_tool_rounds": (1, 64), "max_history": (0, 400),
    "max_message_chars": (1, 200000), "request_timeout_s": (1, 3600),
    "chat_timeout_s": (1, 86400), "status_cache_s": (0, 3600),
    "ram_limit_gb": (0.1, 4096), "max_concurrent": (1, 64),
    "vramPct": (1, 100), "gpuUtilPct": (1, 100), "systemRamPct": (1, 100),
    "pollS": (0.05, 60), "ram_budget_default_pct": (1, 100), "ram_budget_max_pct": (1, 100),
    "context_min": (128, 1048576), "context_max": (128, 4194304),
    "default_context": (128, 4194304), "gpu_min_free_mib": (0, 1048576),
    "idle_unload_seconds": (0, 86400), "missionSoftCapSteps": (1, 10000),
    "missionHardCapSteps": (1, 10000), "missionExtraSteps": (0, 10000),
    "missionCallTimeoutS": (1, 86400), "missionMaxSeconds": (1, 604800),
    "missionPollS": (0.05, 60), "maxReadBytes": (0, 1073741824),
    "maxWriteBytes": (0, 1073741824), "maxContentFileBytes": (0, 1073741824),
    "maxBodyBytes": (0, 8589934592), "maxSnapshotBytes": (0, 1073741824),
    "minFreeBytesReserve": (0, 1099511627776), "maxTreeEntries": (0, 50000),
    "maxSearchHits": (0, 10000), "maxFileSearchResults": (0, 10000),
    "maxSnippetChars": (1, 10000), "writeRouteTimeoutS": (1, 3600),
    "dataset_max_bytes": (1, 1073741824), "lora_rank": (1, 1024),
    "batch_size": (1, 512), "grad_accum": (1, 512), "target_steps": (1, 1000000),
    "checkpoint_every": (1, 100000), "maxTurns": (1, 500), "maxActionsPerTurn": (1, 500),
    "maxActionsInARow": (1, 500), "maxShotsPerChat": (1, 500), "minShotIntervalS": (0, 600),
    "maxShotBytes": (1, 104857600), "screenshotMaxEdge": (64, 8192),
    "maxTypeChars": (1, 100000), "timeout_s": (0.1, 3600), "fetch_timeout_s": (0.1, 3600),
    "max_fetch_bytes": (1024, 104857600), "max_text_chars": (100, 500000),
    "max_links": (0, 10000), "max_sessions": (1, 100), "max_notes": (1, 10000),
    "max_paths": (1, 10000), "default_hops": (1, 10), "max_hops": (1, 10),
    "max_search_seeds": (1, 1000), "max_workspaces": (1, 1000),
    "max_steps_per_workspace": (1, 1000), "top_k": (1, 1000), "candidate_k": (1, 5000),
    "max_attach": (1, 20), "port": (1, 65535), "memory_service_port": (1, 65535),
}
LABELS = {
    "service.name": "Service name", "service.host": "Listen host",
    "service.port": "Listen port", "service.static_dir": "Website folder",
    "service.data_dir": "Data folder", "service.ram_limit_gb": "RAM limit (GB)",
    "service.request_timeout_s": "Request timeout (seconds)",
    "service.chat_timeout_s": "Chat timeout (seconds)",
    "service.max_tool_rounds": "Maximum tool rounds",
    "service.max_tokens": "Maximum answer tokens",
    "service.max_history": "Chat history messages sent",
    "service.max_message_chars": "Maximum message length (characters)",
    "service.status_cache_s": "Status cache (seconds)",
    "service.cache_prompt": "Prompt cache", "service.log_file": "Log file",
    "defaults.local": "Max concurrent agents for local models",
    "defaults.endpoint": "Max concurrent agents for endpoints",
    "defaults.bubba": "Max concurrent agents for Bubba",
    "resources.vramPct": "GPU VRAM threshold (percent)",
    "resources.gpuUtilPct": "GPU utilisation threshold (percent)",
    "resources.systemRamPct": "System RAM threshold (percent)",
    "queueWhenBusy": "Queue agents when resources are busy",
    "perAgent": "Max concurrent agents per agent",
    "modelReasoning": "Model reasoning levels",
    "plainEndpointLevels": "Plain endpoint reasoning list",
    "reasoningHints": "Reasoning level hints",
    "service.request_log": "Request log file",
    "upstreams.llama_swap": "Local model front door URL",
    "upstreams.memory": "Memory service URL", "upstreams.jspace": "J-Space service URL",
    "upstreams.graph": "Graph service URL",
    "chat_models": "Chat model IDs", "tool_precedence": "Tool priority order",
    "auto.roles.general": "Auto general model", "auto.roles.coding": "Auto coding model",
    "auto.roles.long": "Auto long model",
    "auto.context_soft_limit": "Auto long-context soft limit (characters)",
    "default_reasoning": "Default agent reasoning tier",
    "fallback_model": "Fallback model for reset agents",
    "defaultAcceptanceMode": "Default coding approval mode",
    "defaultThinkingMode": "Default coding thinking tier",
    "enabledDefault": "FreeDive starts ON", "browserPath": "FreeDive browser path",
    "readOnlyMode": "Read-only mode for computer use",
    "maxActionsInARow": "Most computer actions in a row",
    "maxShotsPerChat": "Most screenshots kept per chat",
    "minShotIntervalS": "Seconds between screenshots",
    "drives": "Blocked drives", "folders": "Blocked folder names", "paths": "Blocked full paths",
    "windows": "Blocked window titles", "pathPatterns": "Blocked folder name patterns",
    "processes": "Blocked process names",
    "missionSoftCapSteps": "Mission soft step cap",
    "missionExtraSteps": "Extra mission steps after the soft cap",
    "missionHardCapSteps": "Mission hard step cap",
    "missionCallTimeoutS": "Mission call timeout (seconds)",
    "missionMaxSeconds": "Mission wall-time limit (seconds)",
    "missionPollS": "Mission poll interval (seconds)",
}
HELPS = {
    "defaults.local": "Default number of agents that may run at once on local models.",
    "defaults.endpoint": "Default number of agents that may run at once on chat-completions compatible endpoints. High because the work is not on this PC.",
    "defaults.bubba": "Default number of agents that may run at once with Bubba.",
    "resources.vramPct": "Queue new local agents when GPU VRAM in use reaches this percent.",
    "resources.gpuUtilPct": "Queue new local agents when GPU utilisation reaches this percent.",
    "resources.systemRamPct": "Queue new local agents when system RAM use reaches this percent.",
    "queueWhenBusy": "When on, new local or Bubba agents wait in a queue instead of starting at a threshold.",
    "perAgent": "Override the concurrent agent limit for one agent id.",
    "modelReasoning": "Real reasoning levels each model offers, its top level and whether extras can run on top.",
    "plainEndpointLevels": "Plain reasoning list shown when an endpoint does not report its own levels.",
    "reasoningHints": "One plain hint for each reasoning level label.",
    "service.host": "The site listens on this address only. Loopback 127.0.0.1 keeps it on this PC.",
    "service.port": "The local port for the website. The default is 8089. A change takes effect after a full stack restart.",
    "service.max_tool_rounds": "How many model rounds one chat message may use when it calls tools.",
    "service.max_tokens": "The most tokens one model answer may use when no reasoning tier is picked.",
    "service.max_history": "How many earlier chat messages are sent with a new message.",
    "service.max_message_chars": "The longest message the chat box accepts.",
    "service.cache_prompt": "Ask the model server to keep the prompt cache between rounds.",
    "chat_models": "The list of local chat model IDs shown in the Model pickers.",
    "tool_precedence": "Order used when more than one tool service applies. Must list memory, jspace and graph once each.",
    "auto.context_soft_limit": "When the message and history pass this many characters, Auto picks the long model.",
    "default_reasoning": "Reasoning tier a new or reset agent uses.",
    "fallback_model": "Model pick a reset agent uses. Auto lets the server pick.",
    "defaultAcceptanceMode": "How coding chat asks before a file change: ask, ask_once or auto.",
    "defaultThinkingMode": "Thinking tier a new coding chat starts with.",
    "missionSoftCapSteps": "A note appears at this step count and extra steps are allowed.",
    "missionHardCapSteps": "The mission stops at this step count.",
    "missionCallTimeoutS": "Time limit for one model call in a mission, in seconds.",
    "missionMaxSeconds": "Wall-time limit for one mission, in seconds.",
    "missionPollS": "How often the mission worker checks pause and stop, in seconds.",
    "enabledDefault": "Keep this off. FreeDive is optional and off by default.",
    "readOnlyMode": "When on, BubbaAI may look and read the screen but never click or type.",
    "maxActionsInARow": "Most computer actions in a row before BubbaAI must ask the user to carry on.",
    "maxShotsPerChat": "Most screenshots kept for one chat; older ones are deleted first.",
    "minShotIntervalS": "Least time in seconds between two screenshots in one chat (0 means no wait).",
    "windows": "Window titles your do-not-touch list blocks; a match is refused before any action.",
    "pathPatterns": "Whole folder names your do-not-touch list blocks on any fixed drive.",
    "processes": "Process names or paths your do-not-touch list blocks; a window from that process is refused.",
    "drives": "Drives your do-not-touch list blocks, each written as a letter and a colon.",
    "folders": "Folder names your do-not-touch list blocks.",
    "paths": "Full paths your do-not-touch list blocks.",
    "database": "Path to the local database or data folder, relative to the main folder.",
    "root": "Main folder that the other folders are relative to.",
}


FILE_CONTEXT = {
    "website.json": "the website service",
    "website-prompts.json": "the website prompts",
    "coding.json": "the coding workspace",
    "graph.json": "the graph service",
    "jspace.json": "the J-Space service",
    "memory.json": "the memory service",
    "benchmark-tests.json": "the benchmark tests",
    "finetune.json": "the fine-tuner",
    "paths.json": "the project folders",
    "drafter.json": "the drafter models",
    "freedive.json": "FreeDive computer use",
    "computer-scope.json": "the FreeDive deny list",
    "ornith.json": "the Ornith model server",
    "router-fixed-prompts.json": "the router prompts",
    "agents.json": "the Agent Hub",
}
PLAIN_HELP = {
    "data_dir": "Folder where this part keeps its working data.",
    "dataDir": "Folder where FreeDive keeps its working data.",
    "log_file": "File where this part writes its log lines.",
    "request_log": "File where this part writes one line per request.",
    "static_dir": "Folder that holds the website pages and assets.",
    "name": "Name shown for this item in the interface and logs.",
    "host": "Loopback address the server listens on. Keep it at 127.0.0.1.",
    "port": "Local loopback port the server listens on.",
    "request_timeout_s": "Time limit for one request, in seconds.",
    "chat_timeout_s": "Time limit for one chat answer, in seconds.",
    "ram_limit_gb": "Most RAM this part may use, in GB.",
    "ram_safety_gb": "RAM kept free for the rest of the PC, in GB.",
    "cpu_pair_reserve_gb": "RAM kept free when two models run on the CPU, in GB.",
    "status_cache_s": "How long saved status values stay fresh, in seconds.",
    "database": "Path to the local database or data folder, relative to the main folder.",
    "root": "Main folder that the other folders are relative to.",
    "plain_system": "System prompt sent with a plain chat when no tool prompt applies.",
    "memory": "Prompt text for the memory tool.",
    "jspace": "Prompt text for the J-Space tool.",
    "graph": "Prompt text for the graph tool.",
    "general": "Model used by Auto for general chat.",
    "coding": "Model used by Auto for coding work.",
    "long": "Model used by Auto for long messages.",
    "llama_swap": "URL of the local model front door on this PC.",
    "max_hops": "Most hops the graph tool may follow in one query.",
    "default_hops": "Hops the graph tool uses when none is picked.",
    "max_links": "Most links one graph note may hold.",
    "max_notes": "Most notes one graph query may return.",
    "max_paths": "Most paths one graph query may find.",
    "max_search_seeds": "Most starting notes for a graph search.",
    "max_text_chars": "Longest text kept for one item, in characters.",
    "max_title_chars": "Longest title kept for one item, in characters.",
    "max_steps_per_workspace": "Most steps J-Space may take in one workspace.",
    "max_workspaces": "Most workspaces J-Space may hold at once.",
    "top_k": "How many memory results are kept for the answer.",
    "candidate_k": "How many memory candidates are fetched before ranking.",
    "alias": "Short name used for this model entry.",
    "path": "Folder or file path for this model or tool.",
    "upstream": "Local URL of the service this model entry talks to.",
    "mode_flag": "Command flag that selects this service mode.",
    "common_flags": "Command flags shared by every mode.",
    "cpu_flags": "Extra command flags used when the model runs on the CPU.",
    "gpu_flags": "Extra command flags used when the model runs on the GPU.",
    "gpu_tight_modes": "Modes that run with tighter GPU memory.",
    "ephemeral_modes": "Modes that do not keep the model loaded between calls.",
    "gpu_min_free_mib": "Least GPU memory kept free, in MiB.",
    "idle_unload_seconds": "Seconds idle before the model unloads.",
    "monitor_poll_s": "How often the RAM monitor checks usage, in seconds.",
    "graph_hops": "Graph hops used with this memory mode.",
    "maxBodyBytes": "Largest request body the coding service accepts, in bytes.",
    "maxContentFileBytes": "Largest file the coding service reads into a prompt, in bytes.",
    "maxFileSearchResults": "Most file names returned by one file search.",
    "maxReadBytes": "Largest read the coding service returns, in bytes.",
    "maxSearchHits": "Most hits returned by one content search.",
    "maxSnapshotBytes": "Largest snapshot kept for undo, in bytes.",
    "maxSnippetChars": "Longest code snippet shown in a search hit, in characters.",
    "maxWriteBytes": "Largest file the coding service writes in one change, in bytes.",
    "maxTreeEntries": "Most folder entries shown in one tree view.",
    "minFreeBytesReserve": "Disk space kept free before large operations stop, in bytes.",
    "modelListMaxEntries": "Most models listed in one model picker.",
    "modelReadWindowLines": "Lines read around a model search hit.",
    "modelSearchContextLines": "Context lines shown around a model search hit.",
    "modelSearchMaxHits": "Most hits returned to the model from one search.",
    "writeRouteTimeoutS": "Time limit for one file write request, in seconds.",
    "maxTokens": "Most tokens one answer in this tier may use.",
    "rounds": "Most model rounds in this thinking tier.",
    "historyMessages": "Earlier messages sent in this thinking tier.",
    "graphHops": "Graph hops allowed in this thinking tier.",
    "graphWidth": "Graph results kept in this thinking tier.",
    "memoryWidth": "Memory results kept in this thinking tier.",
    "memoryAndGraph": "Use memory and graph tools in this thinking tier.",
    "ourStackOnly": "Use only our own tool stack in this thinking tier.",
    "reviewPass": "Run an extra review pass in this thinking tier.",
    "selfCheck": "Run a self check in this thinking tier.",
    "backups": "Folder that holds the rotating backup slots.",
    "logs": "Folder that holds log files.",
    "models": "Folder that holds local model files.",
    "temp": "Folder for temporary files.",
    "vault": "Folder that holds the notes vault.",
    "tools": "Folder that holds helper tools.",
    "website": "Folder that holds the website files.",
    "runs_subdir": "Subfolder that holds run records.",
    "datasets_subdir": "Subfolder that holds fine-tune datasets.",
    "format": "Format identifier for this config or test file.",
    "note": "Short note for the reader of this config file.",
    "version": "Format version number for this file.",
    "title": "Display title shown in the interface.",
    "kind": "Kind of item this entry describes.",
    "type": "Type of item this entry describes.",
    "trainer": "Trainer command or trainer name for this target.",
    "requires": "What this target or test needs before it can run.",
    "optional": "Extra items that are not required.",
    "implemented": "Whether this part is ready to use.",
    "runs_on_pc": "Whether this part runs on this PC.",
    "runs_on_pc_note": "Plain note about where this part runs.",
    "method": "Method used for this part.",
    "method_note": "Plain note about the method.",
    "files": "Files that belong to this entry.",
    "routes": "Routes that belong to this entry.",
    "advanced": "Advanced options for this entry.",
    "auto_merge": "Whether to merge the trained result back automatically.",
    "base_url": "Address of the base model download.",
    "base_hf": "Base model name on Hugging Face.",
    "base_download_bytes": "Size of the base model download, in bytes.",
    "batch_size": "Rows handled in one training batch.",
    "grad_accum": "Batches added together before one training step.",
    "learning_rate": "Learning rate for training.",
    "lora_rank": "Rank of the LoRA adapter.",
    "quant": "Quantization format for the model file.",
    "target_steps": "Training steps planned for this target.",
    "total_steps_plan": "Planned number of training steps in total.",
    "checkpoint_every": "Save a checkpoint after this many steps.",
    "context_min": "Smallest context length offered, in tokens.",
    "context_max": "Largest context length offered, in tokens.",
    "default_context": "Context length picked by default, in tokens.",
    "context_presets": "Context lengths offered in the picker, in tokens.",
    "dataset_format": "Format of the dataset rows: text, classification, triples or image.",
    "dataset_hint": "Plain hint about the kind of dataset this target expects.",
    "default_target": "Fine-tune target picked by default.",
    "dry_run_step_delay_ms": "Delay per step in a dry run, in milliseconds.",
    "max_dataset_bytes": "Largest dataset accepted, in bytes.",
    "ram_budget_default_pct": "RAM share used by default for fine-tuning, in percent.",
    "ram_budget_max_pct": "Largest RAM share fine-tuning may use, in percent.",
    "use_global_context": "Whether this target uses the shared context settings.",
    "switch_back": "Whether the server switches back to the chat model after training.",
    "needs_reembed": "Whether the memory index must be rebuilt after this step.",
    "browserPath": "Path to the browser program FreeDive uses.",
    "browserCandidates": "Browser program paths checked in order.",
    "cacheDir": "Folder where FreeDive keeps its cache.",
    "callTimeoutS": "Time limit for one FreeDive helper call, in seconds.",
    "helperTimeoutS": "Time limit for one helper script run, in seconds.",
    "helperScript": "Path to the FreeDive helper script.",
    "homeDir": "Home folder used by the browser.",
    "installHome": "Folder where the browser helper is installed.",
    "idleStopS": "Seconds idle before the browser helper stops.",
    "maxActionsPerTurn": "Most computer actions in one turn.",
    "maxActionsInARow": "Most computer actions in a row before BubbaAI must ask the user to carry on.",
    "maxShotsPerChat": "Most screenshots kept for one chat; older ones are deleted first.",
    "minShotIntervalS": "Least time in seconds between two screenshots in one chat (0 means no wait).",
    "readOnlyMode": "When on, BubbaAI may look and read the screen but never click or type.",
    "windows": "Window titles your do-not-touch list blocks; a match is refused before any action.",
    "pathPatterns": "Whole folder names your do-not-touch list blocks on any fixed drive.",
    "processes": "Process names or paths your do-not-touch list blocks; a window from that process is refused.",
    "maxShotBytes": "Largest screenshot file kept, in bytes.",
    "maxTurns": "Most turns one FreeDive task may take.",
    "maxTypeChars": "Most characters typed in one action.",
    "modelsDir": "Folder that holds model files.",
    "orchestratorHook": "Hook that lets FreeDive work with the task runner.",
    "portCandidates": "Local ports checked for the browser helper.",
    "pythonExe": "Path to the Python program used for the helper.",
    "requireWholeScreenConsent": "Ask for clear consent before seeing the whole screen.",
    "screenshotMaxEdge": "Longest side of a saved screenshot, in pixels.",
    "shotsDir": "Folder where FreeDive saves screenshots.",
    "tempDir": "Folder for temporary FreeDive files.",
    "denyListFile": "File that lists places FreeDive must not touch.",
    "drives": "Drives your deny list blocks, each written as a letter and a colon.",
    "folders": "Folder names your deny list blocks.",
    "paths": "Full paths your deny list blocks.",
    "flags": "Extra command line flags for this model.",
    "lora": "LoRA adapter applied to this model.",
    "ctx": "Context length for this model entry, in tokens.",
    "mtp": "Turn multi-token prediction on or off for this entry.",
    "mtp_flags": "Extra flags for multi-token prediction.",
    "mtp_head": "Multi-token prediction head used in this mode.",
    "model": "Model id or file this entry uses.",
    "mode": "Mode this entry starts in.",
    "n_max": "Most draft tokens proposed at once.",
    "entries": "Model entries in this server config.",
    "prompts": "Prompt texts used by the router.",
    "extra_checks": "Extra checks added to the router prompts.",
    "tests": "Benchmark tests defined in this file.",
    "commands": "Commands for this entry.",
    "upstreams": "Local service URLs the website talks to.",
    "upstreams.llama_swap": "Base URL of the local model front door on this PC.",
    "upstreams.graph": "Base URL of the local graph service that the website calls.",
    "upstreams.jspace": "Base URL of the local J-Space service that the website calls.",
    "upstreams.memory": "Base URL of the local memory service that the website calls.",
    "levels": "Reasoning levels this model offers, in order.",
    "reasoning_levels": "Reasoning levels this model offers, in order.",
    "supports_extra": "Whether extra reasoning rounds may run on top of the top level.",
    "top": "Top reasoning level this model offers.",
    "pollS": "How often concurrency limits are checked, in seconds.",
    "coding_system": "System prompt sent with coding chat messages.",
    "missionExtraSteps": "Extra mission steps allowed after the soft cap.",
    "embedder_recall_command": "Command the fine-tuner runs to check recall quality.",
    "embedder_reembed_command": "Command the fine-tuner runs to rebuild memory embeddings.",
    "local_trainer_command": "Command the fine-tuner runs to start a local training run.",
    "memory_service_port": "Local port of the memory service that auto-merge starts.",
    "memory_service_start_command": "Command the fine-tuner runs to start the memory service.",
    "memory_service_start_timeout_s": "Seconds to wait for the memory service to start.",
    "memory_service_stop_command": "Command the fine-tuner runs to stop the memory service.",
    "memory_service_stop_timeout_s": "Seconds to wait for the memory service to stop.",
    "models_dir": "Folder that holds the model files used or exported by the fine-tuner.",
    "trainingPython": "Python program the fine-tuner uses for training; blank uses the bundled Python.",
    "browserArgs": "Extra command line flags passed to the browser helper.",
    "fetch_timeout_s": "Time limit for one page fetch, in seconds.",
    "headless": "Run the browser helper without a visible window.",
    "max_fetch_bytes": "Largest page fetch the browser helper accepts, in bytes.",
    "max_sessions": "Most browser sessions kept open at once.",
    "timeout_s": "Time limit for one browser action, in seconds.",
    "servers": "MCP servers the coding chat may call, each with its command or URL.",
    "max_attach": "Most skill files attached to one chat message.",
}


def _plain_help(file, key, label, value):
    last = _split_key(key)[-1]
    ctx = FILE_CONTEXT.get(file, "this part of the stack")
    specific = PLAIN_HELP.get(key) or PLAIN_HELP.get(last)
    if not specific and key.startswith("reasoningHints."):
        specific = f"Short hint shown for the {label} reasoning level."
    if not specific and file == "finetune.json":
        if key.startswith("target_trainer_commands."):
            specific = f"Command the fine-tuner runs to train the {label} target."
        elif ".export." in key and last == "install":
            specific = "Folder where an exported model is installed for this target."
        elif ".export." in key and last == "tool":
            specific = "Exporter tool that converts and installs this target model."
    if not specific and file == "website.json" and key == "skills.dir":
        specific = "Folder where saved skills are kept, relative to the main folder."
    if not specific and file == "paths.json":
        specific = f"Folder path for {last} files, relative to the main folder or absolute."
    if specific:
        return specific
    return f"Sets {label} for {ctx}."


def _split_key(path):
    return [p for p in str(path).split(".") if p]


def _walk(obj, prefix=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in SKIP_KEYS or str(k).startswith("_"):
                continue
            p = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict) and v:
                out.extend(_walk(v, p))
            else:
                out.append((p, copy.deepcopy(v)))
    return out


def _human_key(key):
    last = _split_key(key)[-1]
    words = []
    cur = ""
    for ch in last.replace("-", "_"):
        if ch == "_":
            if cur:
                words.append(cur)
            cur = ""
        elif ch.isupper() and cur and not cur[-1].isupper():
            words.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        words.append(cur)
    text = " ".join(words).strip()
    return (text[:1].upper() + text[1:]) if text else last


def _default_section(file, key):
    top = _split_key(key)[0]
    last = _split_key(key)[-1]
    if file == "website.json":
        if top == "service":
            if last in ("name", "host", "port", "static_dir", "data_dir", "ram_limit_gb",
                        "status_cache_s", "log_file", "request_log", "request_timeout_s"):
                return "General"
            if last == "max_tool_rounds":
                return "Chat"
            return "Chat"
        if top == "upstreams":
            return "Endpoints"
        if top in ("chat_models", "auto"):
            return "Models"
        if top == "tool_precedence":
            return "Tools"
        return "Advanced"
    if file == "agents.json":
        return "Agents"
    if file == "concurrency.json":
        return "Agents"
    if file == "coding.json":
        if top in ("modelReasoning", "plainEndpointLevels", "reasoningHints"):
            return "Models"
        return "Missions" if top == "mission" or last.startswith("mission") else "Coding"
    if file == "model-cards.json":
        return "Models"
    if file == "website-prompts.json":
        return "Chat" if last == "plain_system" else "Tools"
    if file == "memory.json":
        return "Memory"
    if file == "benchmark-tests.json":
        return "Benchmarks"
    if file == "finetune.json":
        return "Fine-Tune"
    if file == "paths.json":
        return "Backups" if last == "backups" else "Advanced"
    if file in ("graph.json", "jspace.json"):
        return "Tools"
    if file in ("freedive.json", "computer-scope.json"):
        return "Advanced"
    return "Advanced"


def _valid_owner_drive(value):
    s = str(value or "").strip()
    return bool(re.fullmatch(r"[A-Za-z]:\\?", s))


def _valid_owner_path(value):
    s = str(value or "").strip()
    if not s or "\x00" in s:
        return False
    if re.match(r"^[A-Za-z]:[\\/]", s) or s.startswith("\\\\") or s.startswith("//"):
        return True
    return bool(re.match(r"^%[^%]+%[\\/]", s))


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _sentence_case(text):
    s = str(text or "").strip()
    return (s[:1].upper() + s[1:]) if s else s


def _validate_value_raw(file, key, value, original=None):
    """Return an error sentence, or None when the value is allowed."""
    parts = _split_key(key)
    last = parts[-1]
    top = parts[0] if parts else ""
    if last in ("host",):
        if not isinstance(value, str) or value.strip() != "127.0.0.1":
            return "host must be 127.0.0.1, because the site stays on this PC only"
    if last == "port" or last == "memory_service_port" or last.endswith("Port"):
        if not _is_int(value) or not (1 <= value <= 65535):
            return "port must be a whole number between 1 and 65535"
    if file == "website.json" and top == "upstreams":
        if not isinstance(value, str) or not value.strip():
            return "URL must not be empty"
        try:
            u = urlsplit(value.strip())
            port = u.port
        except Exception:
            return "URL is not valid"
        if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost") or port is None:
            return "URL must be a local http address on 127.0.0.1 with a port"
    if last in ENUMS:
        allowed = ENUMS[last]
        if not isinstance(value, str) or value.strip().lower() not in allowed:
            return f"{last} must be one of: {', '.join(allowed)}"
    if file == "website.json" and key == "chat_models":
        if not isinstance(value, list) or not value or not all(isinstance(x, str) and x.strip() for x in value):
            return "chat models must be a non-empty list of model IDs"
    if file == "website.json" and key == "tool_precedence":
        if (not isinstance(value, list) or len(value) != 3
                or sorted(str(x) for x in value) != ["graph", "jspace", "memory"]):
            return "tool priority must list memory, jspace and graph once each"
    if last == "ram_limit_gb":
        if not _is_num(value) or value <= 0 or value > 4096:
            return "RAM limit must be a number above 0 and up to 4096 GB"
    if last == "missionPollS":
        if not _is_num(value) or value <= 0:
            return "mission poll interval must be a number above 0"
    if last == "status_cache_s":
        if not _is_num(value) or value <= 0:
            return "status cache seconds must be a number above 0"

    if file == "concurrency.json":
        if top == "defaults":
            if not _is_int(value) or value < 1:
                return f"{_human_key(key)} must be a whole number of 1 or more"
        if top == "perAgent":
            if not isinstance(value, dict) or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 1 for v in value.values()):
                return "per-agent concurrent limits must be whole numbers of 1 or more"
        if last in ("vramPct", "gpuUtilPct", "systemRamPct"):
            if not _is_int(value) or not (1 <= value <= 100):
                return f"{_human_key(key)} must be a whole number between 1 and 100"
        if last == "pollS":
            if not _is_num(value) or value <= 0:
                return "poll interval must be a number above 0"
    if last == "context_presets":
        if (not isinstance(value, list) or not value
                or not all(_is_int(x) and x > 0 for x in value)):
            return "context presets must be a list of positive whole numbers"
    if last in NONNEG_INT_KEYS and last not in FLOAT_KEYS:
        if not _is_int(value) or value < 0:
            return f"{_human_key(key)} must be a whole number of 0 or more (0 means no limit)"
    if last == "minShotIntervalS":
        if not _is_num(value) or value < 0:
            return "minShotIntervalS must be a number of 0 or more"
    if last in POSITIVE_INT_KEYS and last not in ("dry_run_step_delay_ms", "maxSubscription"):
        if last == "dry_run_step_delay_ms":
            if not _is_int(value) or value < 0:
                return "dry run step delay must be a whole number of 0 or more"
        elif not _is_int(value) or value < 1:
            return f"{_human_key(key)} must be a whole number of 1 or more"
    if file == "freedive.json" and last in ("portCandidates",):
        if (not isinstance(value, list) or not value
                or not all(_is_int(x) and 1 <= x <= 65535 for x in value)):
            return "port candidates must be a list of port numbers"
    if file == "computer-scope.json" and last in ("drives", "folders", "paths", "windows",
                                                    "pathPatterns", "processes", "windowsBoth"):
        if (not isinstance(value, list)
                or not all(isinstance(x, str) and x.strip() for x in value)):
            return f"{last} must be a list of non-empty text items"
        if last == "drives":
            bad = [x for x in value if not _valid_owner_drive(x)]
            if bad:
                return "drives must each be a drive letter and a colon, such as D:"
        if last in ("folders", "pathPatterns"):
            bad = [x for x in value if any(c in x for c in "\\/:*?\"<>|")]
            if bad:
                return f"{last} must hold plain folder names only; add a full path under paths instead"
        if last == "paths":
            bad = [x for x in value if not _valid_owner_path(x)]
            if bad:
                return "paths must each be a full path or start with an environment variable such as %USERPROFILE%"
        if last == "processes":
            bad = [x for x in value if any(c in x for c in '\x00/\\') and not x.strip()]
            if bad:
                return "processes must hold process names or paths"
    if isinstance(original, bool):
        if not isinstance(value, bool):
            return f"{_human_key(key)} must be true or false"
    elif isinstance(original, list):
        if not isinstance(value, list):
            return f"{_human_key(key)} must be a list (JSON array)"
        if original and all(isinstance(x, str) for x in original):
            if not all(isinstance(x, str) for x in value):
                return f"{_human_key(key)} must hold text items only"
        if original and all(_is_int(x) for x in original):
            if not all(_is_int(x) for x in value):
                return f"{_human_key(key)} must hold whole numbers only"
    elif isinstance(original, float):
        if not _is_num(value):
            return f"{_human_key(key)} must be a number"
    elif _is_int(original):
        if not _is_int(value):
            return f"{_human_key(key)} must be a whole number"
    elif isinstance(original, str):
        if not isinstance(value, str):
            return f"{_human_key(key)} must be text"
        if last in REQUIRED_STR_KEYS and not value.strip():
            return f"{_human_key(key)} must not be empty"
    if last in RANGES and _is_num(value):
        lo, hi = RANGES[last]
        if not (lo <= value <= hi):
            return f"{_human_key(key)} must be between {lo} and {hi}"
    if last == "max_attach" and _is_int(value) and not (1 <= value <= 20):
        return "max_attach must be a whole number between 1 and 20"
    return None


def validate_value(file, key, value, original=None):
    err = _validate_value_raw(file, key, value, original)
    return _sentence_case(err) if err else None


def _cross_check(doc, file):
    if file == "coding.json":
        soft = doc.get("missionSoftCapSteps")
        hard = doc.get("missionHardCapSteps")
        if _is_int(soft) and _is_int(hard) and soft > hard:
            return "the soft mission step cap must not be larger than the hard cap"
    if file == "finetune.json":
        lo, hi = doc.get("context_min"), doc.get("context_max")
        mid = doc.get("default_context")
        if all(_is_int(x) for x in (lo, hi, mid)) and not (lo <= mid <= hi):
            return "default context must sit between the minimum and maximum context"
    return None


def _resolve_key_parts(doc, key):
    """Find the real dict keys for a dotted key, even when a key name holds a dot."""
    parts = _split_key(key)
    if isinstance(doc, dict):
        cur = doc
        ok = True
        for p in parts:
            if isinstance(cur, dict) and p in cur:
                cur = cur[p]
            else:
                ok = False
                break
        if ok:
            return parts
        # Search the real key tree by joining each level with dots.
        stack = [(doc, [])]
        while stack:
            node, path = stack.pop()
            if isinstance(node, dict):
                for k, v in node.items():
                    if str(k).startswith("_"):
                        continue
                    npath = path + [str(k)]
                    if ".".join(npath) == str(key):
                        return npath
                    if isinstance(v, dict) and not v:
                        continue
                    stack.append((v, npath))
    raise KeyError(key)


def _get_path(doc, key):
    cur = doc
    for p in _resolve_key_parts(doc, key):
        if not isinstance(cur, dict) or p not in cur:
            raise KeyError(key)
        cur = cur[p]
    return cur


def _set_path(doc, key, value):
    parts = _resolve_key_parts(doc, key)
    cur = doc
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            raise KeyError(key)
        cur = cur[p]
    if parts[-1] not in cur:
        raise KeyError(key)
    cur[parts[-1]] = value


def _local_port_open(port, timeout=0.3):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex(("127.0.0.1", int(port))) == 0
    except Exception:
        return False


def _http_models(url, timeout=0.5):
    import urllib.request
    import urllib.error
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(200000)
            if resp.status != 200:
                return None
            data = json.loads(raw.decode("utf-8", errors="replace"))
            return data
    except Exception:
        return None


def _model_ids(body):
    ids = []
    if not isinstance(body, dict):
        return ids
    for m in (body.get("data") or body.get("models") or []):
        if isinstance(m, dict):
            mid = str(m.get("id") or m.get("name") or m.get("model") or "").strip()
        elif isinstance(m, str):
            mid = m.strip()
        else:
            mid = ""
        if mid and mid not in ids:
            ids.append(mid)
    return ids


PRESETS = (
    {"id": "ollama", "name": "Ollama", "port": 11434,
     "base_url": "http://127.0.0.1:11434/v1",
     "paths": ("/v1/models", "/api/tags")},
    {"id": "lm-studio", "name": "LM Studio", "port": 1234,
     "base_url": "http://127.0.0.1:1234/v1",
     "paths": ("/v1/models", "/models")},
    {"id": "llamacpp", "name": "llama.cpp server", "port": 8080,
     "base_url": "http://127.0.0.1:8080/v1", "alt_port": 8093,
     "alt_base_url": "http://127.0.0.1:8093/v1",
     "paths": ("/v1/models", "/models")},
    {"id": "vllm", "name": "vLLM", "port": 8000,
     "base_url": "http://127.0.0.1:8000/v1",
     "paths": ("/v1/models", "/models")},
    {"id": "custom", "name": "Custom entry", "port": None, "base_url": "",
     "paths": ("/v1/models", "/models")},
)
PRESET_BY_ID = {p["id"]: p for p in PRESETS}


GENERATOR_FILES = ("drafter.json", "ornith.json", "memory.json", "jspace.json", "graph.json",
                   "website.json", "paths.json")
RESTART_FILES = GENERATOR_FILES + ("freedive.json",)
STOP_START = "Close with Stop-Bubba.cmd, then start again with Start-Bubba.cmd."
REBUILD_CMD = "python -B scripts/phase3_slot_config.py"

RESTART_HINTS = {
    "memory.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "jspace.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "graph.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "drafter.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "ornith.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "website.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "paths.json": "Needs a restart; its config rebuilds on save: " + STOP_START,
    "freedive.json": "Needs a restart: " + STOP_START,
}


def restart_note(file):
    return RESTART_HINTS.get(file, "Applies at once; no restart is needed.")


def needs_restart(file):
    return file in RESTART_FILES


class SettingsStore:
    def __init__(self, root, config_dir, data_dir, service=None):
        self.root = Path(root)
        self.config_dir = Path(config_dir)
        self.data_dir = Path(data_dir)
        self.service = service
        self.defaults_file = self.data_dir / "settings" / "defaults.json"

    # ---------- file helpers ----------

    def _files(self):
        if not self.config_dir.is_dir():
            return []
        out = []
        for p in sorted(self.config_dir.glob("*.json")):
            if p.name in SKIP_FILES:
                continue
            out.append(p.name)
        return out

    def _read_doc(self, file):
        path = self.config_dir / file
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, (dict, list)):
            raise ValueError(f"{file} must hold a JSON object")
        return data

    def _write_doc(self, file, doc):
        path = self.config_dir / file
        tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def _row_id(self, file, key):
        return f"{file}::{key}"

    def _split_id(self, rid):
        if not isinstance(rid, str) or "::" not in rid:
            raise ValueError("setting id must use the form <file>::<key>")
        file, key = rid.split("::", 1)
        if file not in self._files() or not key:
            raise ValueError(f"unknown setting: {rid}")
        return file, key

    def _defaults(self):
        if self.defaults_file.is_file():
            try:
                data = json.loads(self.defaults_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {}

    def _seed_defaults(self, catalog):
        if self.defaults_file.is_file():
            return
        try:
            data = {}
            for row in catalog:
                data[row["id"]] = row["value"]
            self.defaults_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.defaults_file.with_name(self.defaults_file.name + f".tmp-{os.getpid()}")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp, self.defaults_file)
        except Exception:
            pass

    # ---------- catalog ----------

    def catalog(self):
        rows = []
        for file in self._files():
            try:
                doc = self._read_doc(file)
            except Exception:
                continue
            for key, value in _walk(doc):
                section = _default_section(file, key)
                label = LABELS.get(key) or (LABELS.get("service." + key) if file == "website.json"
                                            and _split_key(key)[0] == "service" else None)
                if not label:
                    label = LABELS.get(_split_key(key)[-1]) or _human_key(key)
                if key.startswith("service.") and file != "website.json":
                    help_text = None
                else:
                    help_text = HELPS.get(key) or HELPS.get(_split_key(key)[-1])
                if not help_text:
                    help_text = _plain_help(file, key, label, value)
                rtype = ("bool" if isinstance(value, bool) else
                         "int" if _is_int(value) else
                         "float" if isinstance(value, float) else
                         "list" if isinstance(value, list) else
                         "object" if isinstance(value, dict) else "string")
                row = {
                    "id": self._row_id(file, key),
                    "section": section,
                    "file": f"config/{file}",
                    "config_file": file,
                    "key": key,
                    "label": label,
                    "help": help_text,
                    "value": value,
                    "type": rtype,
                    "restart": needs_restart(file),
                    "needs_rebuild": file in GENERATOR_FILES,
                    "restart_note": restart_note(file),
                }
                if rtype in ("int", "float"):
                    last = _split_key(key)[-1]
                    if last in RANGES:
                        row["min"], row["max"] = RANGES[last]
                    elif rtype == "int":
                        row["min"] = 0
                        row["max"] = 2000000000
                    else:
                        row["min"] = 0
                        row["max"] = 1000000000
                    row["step"] = 1 if rtype == "int" else "any"
                if _split_key(key)[-1] in ENUMS:
                    row["choices"] = list(ENUMS[_split_key(key)[-1]])
                if rtype == "list":
                    row["item_type"] = ("json" if value and all(isinstance(x, (dict, list)) for x in value)
                                        else "int" if value and all(_is_int(x) for x in value)
                                        else "float" if value and all(_is_num(x) for x in value)
                                        else "string")
                rows.append(row)
        self._seed_defaults(rows)
        defaults = self._defaults()
        for row in rows:
            row["default"] = defaults.get(row["id"], row["value"])
        order = {s: i for i, s in enumerate(SECTIONS)}
        rows.sort(key=lambda r: (order.get(r["section"], 99), r["file"], r["key"]))
        return rows

    def list_settings(self, query=""):
        rows = self.catalog()
        q = str(query or "").strip().lower()
        if q:
            def hit(r):
                return any(q in str(r.get(k) or "").lower()
                           for k in ("label", "key", "file", "help", "section", "id"))
            rows = [r for r in rows if hit(r)]
        sections = []
        for name in SECTIONS:
            srows = [r for r in rows if r["section"] == name]
            if not srows:
                continue
            sections.append({"name": name, "count": len(srows), "settings": srows})
        endpoints = []
        if self.service is not None:
            try:
                ep = self.service.list_endpoints()
                endpoints = [{"id": e.get("id"), "name": e.get("name"),
                              "base_url": e.get("base_url"), "models": e.get("models") or [],
                              "key_required": False} for e in ep.get("endpoints") or []]
            except Exception:
                endpoints = []
        return {
            "ok": True,
            "query": q,
            "sections": sections,
            "total": len(rows),
            "sections_order": list(SECTIONS),
            "endpoints": endpoints,
            "presets": [{"id": p["id"], "name": p["name"], "port": p["port"],
                         "base_url": p["base_url"],
                         "alt_port": p.get("alt_port"),
                         "alt_base_url": p.get("alt_base_url"),
                         "key_required": False} for p in PRESETS],
            "note": ("Saving writes the config file. Rows marked Needs a restart take effect after you close the stack: " + STOP_START
                     + " Rows marked Rebuilds llama-swap also run " + REBUILD_CMD + "."),
            "restart_steps": STOP_START,
            "rebuild_command": REBUILD_CMD,
        }

    # ---------- save and reset ----------

    def save_setting(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        rid = body.get("id")
        if rid in (None, "") and body.get("file") and body.get("key"):
            rid = self._row_id(body["file"], body["key"])
        file, key = self._split_id(rid)
        if "value" not in body:
            raise ValueError("value is required")
        value = body.get("value")
        doc = self._read_doc(file)
        try:
            original = _get_path(doc, key)
        except KeyError:
            raise ValueError(f"setting {key} was not found in config/{file}")
        err = validate_value(file, key, value, original)
        if err:
            raise ValueError(err)
        trial = copy.deepcopy(doc)
        _set_path(trial, key, value)
        cross = _cross_check(trial, file)
        if cross:
            raise ValueError(_sentence_case(cross))
        self._write_doc(file, trial)
        apply_error = None
        if self.service is not None:
            try:
                self.service.apply_config_change(file, key, value)
            except Exception as e:
                apply_error = f"{type(e).__name__}: {e}"
        rebuild = self._rebuild_swap_config(file)
        rows = [r for r in self.catalog() if r["id"] == rid]
        note = restart_note(file)
        if rebuild.get("ran") and rebuild.get("ok"):
            note += " llama-swap.yaml was rebuilt."
        elif file in GENERATOR_FILES and rebuild.get("note"):
            note += " " + rebuild["note"]
        saved_note = "Saved to config/" + file + "."
        if apply_error:
            saved_note += " The change was saved but did not apply live: " + apply_error
        return {"ok": True, "id": rid, "setting": rows[0] if rows else None,
                "note": saved_note, "restart_note": note,
                "apply_error": apply_error, "rebuild": rebuild}

    def reset_setting(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        rid = body.get("id")
        if rid in (None, "") and body.get("file") and body.get("key"):
            rid = self._row_id(body["file"], body["key"])
        file, key = self._split_id(rid)
        defaults = self._defaults()
        if rid not in defaults:
            raise ValueError(f"no default is saved for {rid}")
        default = defaults[rid]
        doc = self._read_doc(file)
        try:
            _get_path(doc, key)
        except KeyError:
            raise ValueError(f"setting {key} was not found in config/{file}")
        return self._apply_reset(rid, file, key, default)

    def _apply_reset(self, rid, file, key, default):
        doc = self._read_doc(file)
        # Pass 118: validate the default against its own saved shape, not the value
        # a user last saved, so a whole number in a float setting can still reset.
        err = validate_value(file, key, default, default)
        if err:
            raise ValueError("Saved default is not valid: " + err)
        _set_path(doc, key, default)
        self._write_doc(file, doc)
        apply_error = None
        if self.service is not None:
            try:
                self.service.apply_config_change(file, key, default)
            except Exception as e:
                apply_error = f"{type(e).__name__}: {e}"
        rebuild = self._rebuild_swap_config(file)
        rows = [r for r in self.catalog() if r["id"] == rid]
        note = restart_note(file)
        if rebuild.get("ran") and rebuild.get("ok"):
            note += " llama-swap.yaml was rebuilt."
        elif file in GENERATOR_FILES and rebuild.get("note"):
            note += " " + rebuild["note"]
        reset_note = "Reset to the shipped default."
        if apply_error:
            reset_note += " The change was saved but did not apply live: " + apply_error
        return {"ok": True, "id": rid, "setting": rows[0] if rows else None,
                "note": reset_note, "restart_note": note,
                "apply_error": apply_error, "rebuild": rebuild}

    def _rebuild_swap_config(self, file):
        """Rebuild config/llama-swap.yaml from the config files after a save."""
        if file not in GENERATOR_FILES:
            return {"ran": False, "ok": True}
        try:
            in_place = Path(self.config_dir).resolve() == (Path(self.root) / "config").resolve()
        except Exception:
            in_place = False
        if not in_place:
            return {"ran": False, "ok": False,
                    "note": "Run " + REBUILD_CMD + " to rebuild config/llama-swap.yaml."}
        script = Path(self.root) / "scripts" / "phase3_slot_config.py"
        if not script.is_file():
            return {"ran": False, "ok": False,
                    "note": "The generator script was not found. Run " + REBUILD_CMD + " by hand."}
        try:
            proc = subprocess.run([sys.executable, "-B", str(script)], cwd=str(self.root),
                                  capture_output=True, text=True, timeout=120)
        except Exception as e:
            return {"ran": True, "ok": False,
                    "note": f"The llama-swap config was not rebuilt ({type(e).__name__}). Run {REBUILD_CMD} by hand."}
        if proc.returncode == 0:
            return {"ran": True, "ok": True, "note": "Config rebuilt."}
        first = ((proc.stderr or proc.stdout or "").strip().splitlines() or ["generator error"])[0]
        return {"ran": True, "ok": False,
                "note": f"The llama-swap config was not rebuilt: {first[:160]}. Run {REBUILD_CMD} by hand."}

    # ---------- export and import ----------

    def export_settings(self):
        rows = self.catalog()
        values = {r["id"]: r["value"] for r in rows}
        return {
            "ok": True,
            "format": "bubba-settings-v1",
            "exported": datetime.now().astimezone().isoformat(timespec="seconds"),
            "settings": values,
            "count": len(values),
            "note": "No API key is included. Keys stay in the local endpoint store and are never exported.",
        }

    def import_settings(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        raw = body.get("data")
        if isinstance(raw, str):
            try:
                data = json.loads(raw)
            except Exception:
                raise ValueError("That file is not valid JSON. Check that you picked a settings export file.")
        elif isinstance(raw, dict):
            data = raw
        else:
            raise ValueError("data must be a JSON object or JSON text")
        do_apply = bool(body.get("apply") is True)
        incoming = data.get("settings") if isinstance(data, dict) and isinstance(data.get("settings"), dict) else data
        if not isinstance(incoming, dict):
            raise ValueError("import must hold a settings object")
        rows = {r["id"]: r for r in self.catalog()}
        changes = []
        docs = {}
        applied = 0
        for rid, new in incoming.items():
            if rid not in rows:
                changes.append({"id": rid, "status": "error", "reason": "Unknown setting.",
                                "old": None, "new": new})
                continue
            row = rows[rid]
            file, key = row["config_file"], row["key"]
            old = row["value"]
            err = validate_value(file, key, new, old)
            if err:
                changes.append({"id": rid, "file": row["file"], "key": key, "label": row["label"],
                                "status": "error", "reason": err, "old": old, "new": new})
                continue
            if old == new:
                changes.append({"id": rid, "file": row["file"], "key": key, "label": row["label"],
                                "status": "same", "old": old, "new": new})
                continue
            if file not in docs:
                docs[file] = self._read_doc(file)
            trial = copy.deepcopy(docs[file])
            try:
                _set_path(trial, key, new)
            except KeyError:
                changes.append({"id": rid, "file": row["file"], "key": key,
                                "status": "error", "reason": "Setting was not found in file.",
                                "old": old, "new": new})
                continue
            cross = _cross_check(trial, file)
            if cross:
                changes.append({"id": rid, "file": row["file"], "key": key, "label": row["label"],
                                "status": "error", "reason": _sentence_case(cross), "old": old, "new": new})
                continue
            docs[file] = trial
            changes.append({"id": rid, "file": row["file"], "key": key, "label": row["label"],
                            "status": "change", "old": old, "new": new})
            applied += 1
        if do_apply:
            for file, doc in docs.items():
                self._write_doc(file, doc)
            apply_errors = []
            if self.service is not None:
                for ch in changes:
                    if ch["status"] == "change":
                        try:
                            self.service.apply_config_change(_split_id(ch["id"])[0],
                                                             ch["key"], ch["new"])
                        except Exception as e:
                            apply_errors.append(f"{ch.get('key')}: {type(e).__name__}: {e}")
            else:
                apply_errors = []
        else:
            apply_errors = []
        counts = {"change": sum(1 for c in changes if c["status"] == "change"),
                  "same": sum(1 for c in changes if c["status"] == "same"),
                  "error": sum(1 for c in changes if c["status"] == "error")}
        return {
            "ok": True,
            "dry_run": not do_apply,
            "applied": applied if do_apply else 0,
            "would_change": counts["change"],
            "changes": changes,
            "counts": counts,
            "apply_errors": apply_errors,
            "note": ("Preview only. Nothing was written." if not do_apply else
                     f"Applied {counts['change']} change(s); {counts['error']} row(s) were refused."
                     + ((" Some changes did not apply live: " + "; ".join(apply_errors)) if apply_errors else "")),
        }

    # ---------- local server presets and scan ----------

    def scan(self, body=None):
        body = body if isinstance(body, dict) else {}
        overrides = body.get("ports") if isinstance(body.get("ports"), dict) else {}
        timeout = body.get("timeout_s")
        timeout = max(0.05, min(3.0, float(timeout))) if isinstance(timeout, (int, float)) and not isinstance(timeout, bool) else 0.5
        out = []
        for p in PRESETS:
            if p["id"] == "custom" or p.get("port") is None:
                out.append({"id": p["id"], "name": p["name"], "port": None, "base_url": "",
                            "answering": False, "models": [], "busy": False, "free": False,
                            "note": "Type a name, base URL and model id to add any other local server.",
                            "alt_url": None, "alt_port": None, "key_required": False})
                continue
            port = p["port"]
            if p["id"] in overrides:
                try:
                    port = int(overrides[p["id"]])
                except Exception:
                    port = p["port"]
            base_url = p["base_url"] if port == p["port"] else f"http://127.0.0.1:{port}/v1"
            answering = False
            models = []
            busy = False
            note = ""
            alt_url = None
            alt_port = None
            if p["id"] == "llamacpp" and port == 8080:
                if _local_port_open(8080, timeout=0.2):
                    busy = True
                    note = "Port 8080 is in use (our llama-swap front door). Use 8093 instead."
                    alt_port = p.get("alt_port")
                    alt_url = p.get("alt_base_url")
                else:
                    note = "Port 8080 is free. Start a llama.cpp server there, then scan again."
            else:
                for path in p["paths"]:
                    if base_url.endswith("/v1"):
                        if path == "/api/tags":
                            url = base_url[:-3] + path
                        elif path == "/v1/models":
                            url = base_url + "/models"
                        else:
                            url = base_url + path
                    else:
                        url = base_url + path
                    body_json = _http_models(url, timeout=timeout)
                    if body_json is not None:
                        answering = True
                        models = _model_ids(body_json)
                        break
                if answering:
                    note = (f"Server answered on port {port}." if models
                            else f"Server answered on port {port}, but returned no model ids.")
                else:
                    free = not _local_port_open(port, timeout=0.15)
                    note = (f"No local server answered on port {port}." if free
                            else f"Port {port} is busy but did not answer like a model server.")
            out.append({"id": p["id"], "name": p["name"], "port": port, "base_url": base_url,
                        "answering": answering, "models": models, "busy": busy,
                        "free": (not answering and not busy), "note": note,
                        "alt_url": alt_url, "alt_port": alt_port, "key_required": False})
        return {"ok": True, "presets": out,
                "note": "Scan checked loopback ports only. Add any server with one click; no API key is needed for a local server."}

    def add_preset(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        if self.service is None:
            raise ValueError("Endpoint store is not available.")
        pid = str(body.get("preset_id") or "").strip()
        preset = PRESET_BY_ID.get(pid)
        if preset is None:
            raise ValueError("Preset must be one of: " + ", ".join(PRESET_BY_ID))
        name = str(body.get("name") or preset["name"]).strip()
        if pid == "custom":
            base_url = str(body.get("base_url") or "").strip().rstrip("/")
            model = str(body.get("model") or "").strip()
            if not base_url or not model:
                raise ValueError("Custom entry needs a name, a base URL and a model id.")
            models = [model]
            if isinstance(body.get("models"), list):
                models = [str(x).strip() for x in body["models"] if str(x).strip()] or [model]
            res = self.service.save_endpoint({"name": name, "base_url": base_url, "models": models})
            return {"ok": True, "preset_id": pid, "endpoint": res.get("endpoint"),
                    "endpoints": res.get("endpoints"), "models": res.get("models"),
                    "note": "Added the custom local server. It needs no API key."}
        use_alt = body.get("use_alt") is True
        if pid == "llamacpp" and not use_alt and _local_port_open(8080, timeout=0.2):
            raise ValueError("Port 8080 is in use (our llama-swap front door). Use port 8093 instead.")
        base_url = preset["base_url"]
        if use_alt and preset.get("alt_base_url"):
            base_url = preset["alt_base_url"]
        if isinstance(body.get("base_url"), str) and body["base_url"].strip():
            base_url = body["base_url"].strip().rstrip("/")
        models = []
        if isinstance(body.get("models"), list):
            models = [str(x).strip() for x in body["models"] if str(x).strip()]
        if isinstance(body.get("model"), str) and body["model"].strip():
            if body["model"].strip() not in models:
                models.append(body["model"].strip())
        if not models:
            m_port = re.match(r"^https?://(?:127\.0\.0\.1|localhost):(\d+)(?:/|$)", base_url.lower())
            if m_port and not _local_port_open(int(m_port.group(1)), timeout=0.2):
                raise ValueError("No local server answered on port " + m_port.group(1)
                                 + ". Start it first, or type a model id and add it again.")
            try:
                got = self.service.fetch_endpoint_models({"base_url": base_url})
                models = [str(x) for x in (got.get("models") or []) if str(x).strip()]
            except Exception as e:
                raise ValueError(f"The server at {base_url} did not answer with a model list. "
                                 "Check that it is running and that the address and port are right, "
                                 "or type a model id and add it again.")
        if not models:
            raise ValueError("The server returned no model ids; type a model id and add it again.")
        res = self.service.save_endpoint({"name": name, "base_url": base_url, "models": models})
        return {"ok": True, "preset_id": pid, "endpoint": res.get("endpoint"),
                "endpoints": res.get("endpoints"), "models": res.get("models"),
                "note": "Added the local server. It needs no API key and is just another model source."}


def usage_storage(root, service):
    """Disk free, backups size and RAM for the Usage strip next to the token tables."""
    out = {"disk": {}, "backups": {}, "ram": {}}
    try:
        du = shutil.disk_usage(str(root))
        out["disk"] = {"path": str(root), "total_bytes": du.total, "free_bytes": du.free,
                       "used_bytes": du.used}
    except Exception as e:
        out["disk"] = {"error": str(e)}
    try:
        bdir = Path(root) / "backups"
        total = 0
        files = 0
        if bdir.is_dir():
            for p in bdir.rglob("*"):
                try:
                    if p.is_file():
                        total += p.stat().st_size
                        files += 1
                except OSError:
                    pass
        out["backups"] = {"path": str(bdir), "bytes": total, "files": files,
                          "cap_bytes": 400 * 1024 ** 3}
    except Exception as e:
        out["backups"] = {"error": str(e)}
    try:
        if service is not None:
            st = service.status()
            out["ram"] = st.get("system", {}).get("ram", {}) or {}
            out["ram"]["limit_gb"] = getattr(service, "ram_limit_gb", None)
    except Exception as e:
        out["ram"] = {"error": str(e)}
    return out
