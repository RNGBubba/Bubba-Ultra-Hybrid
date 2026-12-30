# Memory Load Policy and Scheduling

Status: written 2026-12-29 for vault batch 2. Level: Builder. Path: P3.
Folder: `30 Memory\`.

The memory service needs two small models: an **embedder** (turns text into a list of numbers) and
a **reranker** (puts search results in order). Together they are the **pair**. The pair can run on
the graphics card (GPU) or on the main processor and memory (CPU/RAM). It does not always fit on
the card beside the main chat model. So the service picks a **load policy** for each request: the
rule for where the pair runs and whether it stays loaded.

## The settings that drive it

These keys are in `config\memory.json` under `service`:

| Key | Default | Meaning |
| --- | ---: | --- |
| `gpu_min_free_mib` | 2400 | The card must have at least this much free VRAM (free memory on the GPU) to load the pair there. |
| `ram_limit_gb` | 19.2 | The project RAM limit (60 percent of a 32 GB machine). |
| `cpu_pair_reserve_gb` | 2.4 | Extra RAM held back before the pair is allowed to stay on the CPU. |
| `ram_safety_gb` | 0.3 | Safety margin under the RAM limit. |
| `idle_unload_seconds` | 120 | A GPU-loaded pair is unloaded after this much idle time. |
| `monitor_poll_s` | 0.5 | How often the monitor thread checks free GPU memory. |
| `ephemeral_modes` | `["bubba-9b-long"]` | If llama-swap is running one of these model IDs, the pair is unloaded after every request. |
| `gpu_tight_modes` | `bubba-9b`, `bubba-9b-long`, `bubba-4b-256k`, `bubba-4b-coding` | When llama-swap runs one of these IDs, a GPU-loaded pair is unloaded. |

`bubba-9b-long` is the long-context Ornith model used by Mode C. **Ephemeral** means the pair is
loaded for one request and removed right after it, so it is never kept resident beside Mode C.

## The policy, in order

1. **GPU:** free VRAM is at least 2400 MiB and no ephemeral mode is running. Both children start on
   the card with `--n-gpu-layers 99`. This is the normal Mode A case.
2. **CPU/RAM, both resident:** free VRAM is below the threshold, but used RAM plus 2.4 GB reserve
   stays under `19.2 GB - 0.3 GB`. Both children start with `--device none --n-gpu-layers 0` and
   stay loaded between requests.
3. **CPU/RAM, one at a time:** even that does not fit (for example a busy desktop with little free
   RAM). The embedder runs and stops, then the reranker runs and stops, for each request.
4. **Ephemeral beside Mode C:** when llama-swap runs `bubba-9b-long`, both children unload after
   every request, no matter where they ran.
5. **Monitor thread:** every 0.5 s it checks the running state. If a tight mode starts or free VRAM
   drops, it unloads a GPU-loaded pair. It also unloads the pair after 120 s idle.

## Decision table per mode

| Mode | Model ID | Free VRAM | Typical policy |
| --- | --- | --- | --- |
| A Quick | `bubba-4b` | room on the card | GPU pair, both loaded |
| B Standard | `bubba-4b-coding` and `bubba-9b` | tight | CPU/RAM both resident, or one at a time if RAM is low |
| C Deep | `bubba-9b-long` | tight | ephemeral, unloaded after each request |
| D Max | `bubba-4b-256k` | tight | CPU/RAM both resident |

The policy values are live decisions, not fixed modes. In Mode B a save call may unload the pair
when RAM is tight, and the next search may keep both when RAM has room. Both stay under the RAM
limit.

## Flow chart

```
request arrives (save or search)
        |
        v
read live free VRAM and used RAM
        |
        v
ephemeral mode running? -- yes --> use CPU, unload after request
        |
       no
        v
free VRAM >= 2400 MiB? -- yes --> load pair on GPU
        |
       no
        v
RAM + 2.4 GB <= 19.2 - 0.3 GB? -- yes --> load both on CPU, keep resident
        |
       no
        v
load embedder, run, stop; load reranker, run, stop (one at a time)
        |
        v
monitor thread: tight mode or low VRAM or 120 s idle --> unload GPU pair
```

## Why the pair does not stay on the GPU beside B or C

The Phase 5 gate showed the pair fits on the card beside Mode A. It does not fit beside Mode B or
Mode C, because those modes keep larger chat model sets in VRAM. The policy protects the chat
models first and uses RAM when the card is tight. See [[Server and Ports]] for the port map and
[[Memory Recall and Search Pipeline]] for the search stages that call the two models.

## Links

- [[Memory Overview]]
- [[Embedding and Reranker]]
- [[Memory Service API and Tools]]
- [[Memory Recall and Search Pipeline]]
- [[Memory Store Schema]]
- [[Server and Ports]]
- [[Index]]
