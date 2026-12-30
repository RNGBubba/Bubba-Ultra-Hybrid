# Public-Style Suites

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Benchmarks\`.

A **public-style suite** is our own test built in the same shape as a public benchmark: a catalogue
entry, a pinned dataset folder with a manifest, a loader, a prompt builder, a code scorer and a
saved run. It is **not** an official leaderboard run. The three suites live in
`scripts\public_suites.py`.

## The three suites

| Suite id | Mirrors | What it does | Scoring |
| --- | --- | --- | --- |
| `livecodebench_style` | LiveCodeBench | Contest-style coding problems with hidden tests, a contest date cut-off, and pass@1 per problem. | Each problem runs code against hidden tests in a fresh temporary folder. |
| `bfcl_style` | BFCL V4 | Single-turn tool calls, multiple-choice tool choice, and multi-turn chains. | AST-style call check (tool name, required and allowed parameters), per-turn state and response checks, and V4 category weights renormalised over the covered segments. |
| `longctx_style` | RULER and LongBench v2 | The same task family (a fact recall item and a 4-way accuracy item) at 8k, 32k, 128k and 256k windows. | Accuracy and recall from the code scorer. Tokens per second comes from llama-server timings and is reported separately. |

The BFCL V4 category weights are Non-Live 10, Live 10, Irrelevance 10, Multi-Turn 30 and Agentic
40. They are renormalised over the segments this offline suite covers.

## Sample data vs official data

- The official datasets are download-only, so **6 sample and manifest files ship** under
  `benchmarks\data\`: `livecodebench_style`, `bfcl_style` and `longctx_style`. They let the Quick
  sample suites run offline.
- `scripts\fetch_public_benchmarks.py --only livecodebench_style` pulls the official
  `release_v6` files at run time. With no `--only`, the fetch script gets all public data.
- Every sample row is marked as sample data in its manifest. A sample score is not an official
  leaderboard score and the page labels it as a public-style result.

## Example tool-call test item

A `bfcl_style` single-turn item looks like this example:

```
{
  "id": "bfcl-style-single-001",
  "turns": [
    {"role": "user", "content": "What is the weather in Oslo? Use the weather tool."}
  ],
  "tools": [
    {"name": "get_weather", "parameters": {"city": {"type": "string", "required": true}}}
  ],
  "expected": {"name": "get_weather", "arguments": {"city": "Oslo"}}
}
```

The **code scorer** parses the model reply, checks the tool name and the arguments against the
expected call, and records pass or fail. A malformed call fails the item; the runner does not
guess.

## Manifest to score flow

```
benchmarks\data\<suite>\manifest.json  (pinned files, hashes, item counts, sample flag)
        |
        v
scripts\public_suites.py loads items and builds prompts
        |
        v
benchmark_service sends prompts through llama-swap
        |
        v
code scorer (hidden tests / AST call check / exact answer)
        |
        v
saved run record with per-item pass or fail and the suite score
```

## Limits

- These suites mirror the public families. They do not replace the official runs, and their scores
  are never put in the published-model comparison chart as official scores.
- Long-context items at 128k and 256k depend on the serving mode and model used. The runner
  reports the mode and model with every run.
- No completed public-style score for Bubba 4B is claimed at the 2026-12-29 release audit.

## Links

- [[Benchmarks Guide]]
- [[Public Benchmarks and Published Scores]]
- [[Diagnostic Benchmark Suites]]
- [[Benchmarks]]
- [[Script Catalog - Website and Features]]
- [[Index]]
