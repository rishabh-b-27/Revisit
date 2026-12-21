# Three small experiments in Revisit

Try the question “Which deal needed a leadership handover?” The source says “succession plan”. That wording difference is why the archive uses two ways to search.

## Search

The [browser search](../hosted/assets/archive.js) splits each note into sentences. One list uses BM25 for exact words. The other compares normalized vectors with cosine similarity. The nine dimensions count vocabulary for topics like leadership, returns and lending. They're hand-written and easy to inspect. Unfamiliar synonyms can still get missed.

Each list contributes its top 12 to reciprocal rank fusion. A second pass scores query coverage, adjacent words and cosine similarity. A named project narrows the search first. Results show the project, date, sentence number and original note. The public page uses eight fictional notes. The Django screen uses the active account's loaded workspace in the browser.

The MCP tool and CLI run the same index on sample.json, then give the top three sentences to Qwen. Only a valid source index and an exact span can be displayed. Otherwise the first matching sentence is quoted directly. An empty search returns no answer. A citation proves the words exist and can still be irrelevant. This is a small extractive RAG experiment.

## Try it locally

Run these from the repository root with Python 3.13 and Node 24. The MCP dependencies stay separate from Django.

    python3 -m venv .lab
    source .lab/bin/activate
    python -m pip install -r lab/requirements.txt
    python -m unittest lab.checks
    python -m lab.server

The last command waits for a client on standard input. If you use Codex CLI, run `python -m lab.agent` instead to open a session with Revisit attached. It leaves global settings unchanged. For a client that supports MCP over stdio, use this example with your own absolute paths. Launch it from the repository root or set its working directory.

    {
      "mcpServers": {
        "revisit": {
          "command": "/absolute/path/Revisit/.lab/bin/python",
          "args": ["-m", "lab.server"],
          "cwd": "/absolute/path/Revisit",
          "env": {"REVISIT_REPO": "rishabh-b-27/Revisit", "REVISIT_CONTAINER": "revisit"}
        }
      }
    }

Start with “Trace the latest failed run, show the first failing step and link the evidence.” For a pull request, give its number.

| Tool | What it reads |
| --- | --- |
| recent_runs | Latest 10 Actions runs |
| trace_pr | First 100 changed paths and up to 30 runs per head or merge commit |
| failed_steps | Failed steps from the first 100 jobs in a run |
| job_log | Last 80 lines from a failed job |
| container_logs | Status and up to 150 lines for one local Docker container |
| ask_archive | Cited answers from the fictional archive |

Set GITHUB_TOKEN through your client's secret settings if needed. Use read access to Actions, contents and pull requests for the selected repository. The GitHub token stays with GitHub when a log request redirects to signed storage. The Docker CLI must already have access to the intended daemon. The server offers no arbitrary shell commands, deployment writes or container restarts. Redaction is best effort. Review logs before sharing them. The public Sites app has no connection to Docker or GitHub credentials.

## Model and evaluation

For the archive tool and evaluation, install the inference wheel in the same environment. Use cpu on Linux x86-64 or metal on Apple silicon. Inference here runs on CPU for comparison.

    python -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.38
    python -m lab.local
    python -m lab.archive "Which deal needed a leadership handover?"
    python -m lab.score

The downloader checks the pinned [Qwen2.5 0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) file (491 MB). Weights stay out of Git. The five debugging tools work without weights.

Every push and PR runs the actual prompt text from Extract.swift against 30 notes and the archive prompt against 12 labelled queries. GitHub Actions saves per-case scores.json and a job summary. Source accuracy includes three correct abstentions when no evidence exists. The suite also reports fallback use, generated tokens, input tokens and p95 inference time. Timing excludes loading weights and Node retrieval. Local inference has zero API charges. Machine and runner costs are outside that figure.

These development fixtures are tiny. They help catch regressions and do not predict accuracy on client data. The Linux model tests prompt portability. To measure Apple Foundation Models itself use the [Mac evaluation](../evaluation/README.md). For a model change update the revision, filename and checksum in model.json and confirm the chat template in local.py matches the new model.

## What went wrong in the first run

Free-form Qwen output matched zero of 30 parsed classifications. It kept returning sentences where the parser required indexes. The benchmark now constrains decoding to legal labels and sentence numbers and supplies the rules engine's guess in the user turn. It reports that baseline separately. The archive grammar allows only retrieved sentences. A relevant-looking quote can still answer the wrong question.

On the local development set, the rules-assisted model matched 21 of 30 blockers, tied with rules alone. The archive returned the expected source or abstention on 11 of 12 questions. The nine supported answers all used model-selected quotes. The question about a fund hurdle selected Meridian instead of Halcyon. The reranker alone put Halcyon first. These results are a reason to keep the browser on direct retrieval.

The CI job fails below 15 correct blockers or 7 correct archive cases, above 720 tokens per case or above 20 seconds p95 inference per task. These are project guardrails, not industry benchmarks. A change to Apple's on-device model needs a Mac rerun. The portable check covers changes to the shared prompt and pinned Qwen model.
