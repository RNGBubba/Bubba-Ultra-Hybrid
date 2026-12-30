# Words - Training, Benchmarks, Safety and Release

Status: written 2026-12-29 for vault batch 2. Level: User, Builder and Maintainer.
Folder: `90 Reference\Terms\`. Part of the hub [[Words List]].

This page is the entry point for training, benchmark, safety and release words (vault batch 3,
2026-12-30). It defines words added or sharpened in vault batches 2 and 3. The main table in [[Words List]] still holds every older term.

| Word | Plain meaning |
| --- | --- |
| Data guard | The fine-tune check that refuses dataset rows that copy a public benchmark question or answer. It lives in `scripts\trainer_data.py`. See [[Fine-tune Data Guard and Leak Check]]. |
| Leak check | The same guard seen from the result side: it makes sure a trained model was not taught benchmark answers. |
| Fail closed | Refuse and stop when a safety file or data file is missing or broken, instead of letting the action through. |
| Official benchmark data | The dataset files published by the benchmark makers, fetched into `benchmarks\data\<benchmark>\`. They do not ship. |
| Prompt overlap | A dataset row that matches a public benchmark question closely enough to count as a leak. |
| Answer overlap | A dataset row that matches a public benchmark answer closely enough to count as a leak. |
| Guard totals | The counts saved with a dataset record after the guard runs: prompts checked, answers checked and guard version. |
| Per-part test | One of the 8 readable tests in `config\benchmark-tests.json`, each with 2 checks scored 0 to 100. |
| Full-system benchmark | A run through the whole stack (llama-swap, memory, J-Space, graph, router, website) in one Bubba Mode or all four. |
| Public benchmark | A test made by another group with a fixed dataset and its own official scorer. Seven can run here. |
| Published score | A number the model maker printed on its model card, stored as the exact printed text. Never a Bubba result. |
| Reference bar | A published score of a base or peer model shown beside our own bar for comparison, with its source label. |
| Model-only run | A benchmark run against the bare model through llama-swap, with no tools, no memory and no extra system prompt. |
| Full-stack run | A benchmark run through the whole BubbaAI stack with its prompts and tools. It is never labelled model only. |
| Public-style suite | Our own suite built in the shape of a public benchmark with a catalogue entry, manifest, loader, prompt builder and code scorer. It is not an official leaderboard run. |
| Code scorer | A scoring program that checks an answer or runs code against hidden tests. It gives the same score every time. |
| Deterministic scorer | A scorer with no language-model judge in it: fixed rules, exact answers or code checks. |
| Judge layer | An optional model judge for diagnostic runs only. It gives a second opinion and never changes the code score. |
| Judge prompt version | The version tag of the judge prompt (`judge-answer-pass-v1`), saved with every judged run. |
| Diagnostic suite | One of our own hard tests S1 to S8. Never shown on the published-model chart and never mixed into public scores. |
| Gold answer | The fixed correct answer saved with a generated diagnostic item. |
| Failure record | The structured note for a failed item: which part broke, what was expected and what came back. |
| Quick set / Full set | The two sizes of a diagnostic suite, for a short check or a full run. |
| pass@1 | The share of coding problems solved by one attempt, each problem counted once. |
| Hidden tests | Test files a coding item runs against after the model writes its code. The model never sees them. |
| AST check | A scoring check that reads the parsed structure of a tool call (name, arguments) instead of matching text loosely. |
| Contest date cut-off | The rule in a coding-style suite that only uses problems published before a chosen date, so a model cannot have seen newer ones. |
| Sample manifest | The JSON file beside the 6 offline sample files under `benchmarks\data\`, naming files, hashes, item counts and the sample flag. |
| Release pack | The four release documents: release notes, Hugging Face upload list, model card and release-day checklist. See [[Release Notes, HF Upload and Public Set]]. |
| Release gate | The set of checks that must pass before a release, with one go or no go answer. |
| Blocker | A problem or missing decision that stops the release until it is fixed. |
| Public set | The tracked files and the 8 model files that may go to other people. Everything else stays local. |
| Upload target | One destination for release files: the Hugging Face model repo, or the GitHub project repo. |
| Model card | The public page that describes a model: files, how to run it, base models, licences and test limits. |
| Pointer file | The small text file Git LFS puts in place of a big file when LFS did not run, for example in a ZIP download. |
| History hygiene | Keeping the Git history free of private names, machine names and personal paths. |
| Public clone | A fresh clone of the public repo used to prove release gates. |
| Stray ninth file | The local test file `models\qwen2.5-0.5b-instruct-q4_k_m.gguf` that is not on the upload list and must never be uploaded. |
| Owed decision | A release choice only MrBubba can make, such as a licence revenue cap, the repo name or visibility. |
| Diagnostic | A plain check or report that helps find why something is not working, such as a service `GET /health` answer on 8080, 8084, 8087, 8088, 8089 or 8090, or a test output line that names the failing part and the next step. A diagnostic suite is one of our own hard tests S1 to S8. See [[Server and Ports]] and [[Diagnostic Benchmark Suites]]. |
| Public-style suite | A benchmark suite built in the style of a public benchmark, stored under `benchmarks/data/` and run by `scripts/public_suites.py`. Three public-style suites ship with 6 sample and manifest files; they are not the official data. See [[Public-Style Suites]]. |
| Auto-merge | After a completed fine-tune run, the trainer merges the new adapter into a ready model and can swap one active model per part in one step (pass 57, on by default), keeping snapshots and Rollback under `backups/auto-merge`. See [[Fine-tune Auto-merge, Rollback and Snapshots]]. |
| PEFT | Parameter-Efficient Fine-Tuning: the Python library (`peft` 0.22.0 in the trainer Python) that adds small trainable adapter matrices (LoRA) to a frozen base model. See [[Own Trainer Design]]. |
| Leak check | The Fine-tuner guard that compares every dataset row with public benchmark prompts and answers before a run. The official benchmark files do not ship; fetch them with `scripts\fetch_public_benchmarks.py`. The guard fails closed until they exist. See [[Fine-tune Data Guard and Leak Check]]. |
| Threat model | A short list of what could go wrong and which guard stops it. Here the guards are listed in [[Server and Ports]] and [[Serving Front Door and API Key]]: loopback bind only, Host and Origin checks, JSON required on POST, the `data/` folder blocked, and the serving key kept out of the tracked config. See [[Security Model and Threat Model]]. |
| CSRF | Cross-Site Request Forgery: a trick where another website makes your browser send a request to this local site. The website refuses POSTs unless the Origin is its own page on 8089 and the Content-Type is `application/json`; see [[Server and Ports]] and [[Security Model and Threat Model]]. |

## Links

- [[Words List]]
- [[Words - Models and Engine]]
- [[Words - Website, Chat and Coding]]
- [[Words - Memory, J-Space and Graph]]
- [[Fine-tune Data Guard and Leak Check]]
- [[Public Benchmarks and Published Scores]]
- [[Release Notes, HF Upload and Public Set]]
- [[Index]]
