#!/usr/bin/env python3
"""
Autonomous crypto strategy research loop.

Requires environment variables:
  LLM_API_KEY
  LLM_PROVIDER (anthropic or openai)
  MODEL_NAME

Optional:
  COIN_ID, DAYS, MAX_ITERS, DATA_DIR, FEE, SLIPPAGE
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import requests

REPO_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_DIR))

DATA_DIR = Path(os.environ.get("DATA_DIR", str(REPO_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

LLM_API_KEY = os.environ.get("LLM_API_KEY")
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "openai").lower()
MODEL_NAME = os.environ.get("MODEL_NAME", "gpt-4")
MAX_ITERS = int(os.environ.get("MAX_ITERS", "10"))


def log(msg: str, level: str = "INFO"):
    print(f"[{datetime.now().isoformat()}] [{level}] {msg}")


def call_llm(prompt: str) -> str:
    """Call Anthropic or OpenAI-compatible chat completion endpoint."""
    if LLM_PROVIDER == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": LLM_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        data = {
            "model": MODEL_NAME,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}],
        }
    else:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        data = {
            "model": MODEL_NAME,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}],
        }

    response = requests.post(url, headers=headers, json=data, timeout=120)
    response.raise_for_status()
    payload = response.json()

    if LLM_PROVIDER == "anthropic":
        return payload["content"][0]["text"]
    return payload["choices"][0]["message"]["content"]


def extract_code(response: str) -> str:
    """Extract the contents of the first or largest ```python ... ``` block."""
    blocks = re.findall(r"```python\s*\n(.+?)```", response, re.DOTALL)
    if not blocks:
        blocks = re.findall(r"```\s*\n(.+?)```", response, re.DOTALL)
    if not blocks:
        if "CODE:" in response:
            return response.split("CODE:")[-1].strip()
        return ""
    return max(blocks, key=len).strip()


def read_strategy() -> str:
    return (REPO_DIR / "strategy.py").read_text()


def write_strategy(code: str):
    (REPO_DIR / "strategy.py").write_text(code)


def git_commit(message: str):
    subprocess.run(["git", "add", "strategy.py"], cwd=REPO_DIR, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=REPO_DIR, check=True)


def git_reset():
    subprocess.run(["git", "reset", "--hard", "HEAD~1"], cwd=REPO_DIR, check=True)


def git_short_hash() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=REPO_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def run_evaluate() -> str:
    result = subprocess.run(
        ["python", "evaluate.py"],
        cwd=REPO_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return result.stdout + "\n" + result.stderr


def parse_metrics(output: str) -> dict:
    """Parse the autoresearch output block."""
    metrics = {}
    in_block = False
    for line in output.splitlines():
        if line.strip() == "---":
            in_block = True
            continue
        if not in_block:
            continue
        key, _, value = line.partition(":")
        if key and value:
            key = key.strip()
            value = value.strip()
            try:
                metrics[key] = float(value) if "." in value else int(value)
            except ValueError:
                metrics[key] = value
    return metrics


def append_result(commit: str, metrics: dict, status: str, description: str):
    results_file = DATA_DIR / "results.tsv"
    header = (
        "commit\tsharpe_ratio\ttotal_return\tmax_drawdown\t"
        "num_trades\twin_rate\tstatus\tdescription"
    )
    if not results_file.exists():
        results_file.write_text(header + "\n")
    line = (
        f"{commit}\t"
        f"{metrics.get('sharpe_ratio', 0):.6f}\t"
        f"{metrics.get('total_return', 0):.6f}\t"
        f"{metrics.get('max_drawdown', 0):.6f}\t"
        f"{metrics.get('num_trades', 0)}\t"
        f"{metrics.get('win_rate', 0):.6f}\t"
        f"{status}\t{description}"
    )
    with open(results_file, "a") as f:
        f.write(line + "\n")


def build_prompt(program: str, strategy: str, last_output: str, results: str) -> str:
    return f"""{program}

Current strategy.py:
```python
{strategy}
```

Most recent evaluation output:
{last_output}

Experiment history (if any):
{results}

Edit the strategy. Return ONLY the new contents of strategy.py in a single ```python ... ``` block.
"""


def ensure_safe_branch():
    """Refuse to run autoresearch on the main/master branch."""
    result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=REPO_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    branch = result.stdout.strip()
    if branch in ("main", "master"):
        log("Running the agent loop directly on main/master is unsafe.", "ERROR")
        log("Create a feature branch first, for example:", "ERROR")
        log("  git checkout -b autoresearch/crypto-$(date +%b%d)", "ERROR")
        sys.exit(1)


def commit_baseline_if_needed():
    """Commit the current strategy.py as the baseline if it is uncommitted."""
    subprocess.run(["git", "add", "strategy.py"], cwd=REPO_DIR, check=True)
    diff = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=REPO_DIR,
    )
    if diff.returncode != 0:
        git_commit("baseline")


def main():
    if not LLM_API_KEY:
        log("LLM_API_KEY is not set. Set it and LLM_PROVIDER/MODEL_NAME.", "ERROR")
        sys.exit(1)

    ensure_safe_branch()
    commit_baseline_if_needed()

    program = (REPO_DIR / "program.md").read_text()

    log("Running baseline...")
    baseline_output = run_evaluate()
    baseline_metrics = parse_metrics(baseline_output)
    log(f"Baseline metrics: {baseline_metrics}")
    if not baseline_metrics:
        log("Could not parse baseline metrics. Is evaluate.py working?", "ERROR")
        sys.exit(1)

    best_sharpe = baseline_metrics.get("sharpe_ratio", -999.0)
    append_result(
        git_short_hash(),
        baseline_metrics,
        "keep",
        "baseline",
    )

    for i in range(MAX_ITERS):
        log(f"Iteration {i + 1}/{MAX_ITERS}")
        strategy_code = read_strategy()
        results_text = (
            (DATA_DIR / "results.tsv").read_text()
            if (DATA_DIR / "results.tsv").exists()
            else "No results yet."
        )
        prompt = build_prompt(program, strategy_code, baseline_output, results_text)

        try:
            response = call_llm(prompt)
            new_code = extract_code(response)
            if not new_code:
                log("No code block found in LLM response. Skipping.", "ERROR")
                continue

            write_strategy(new_code)
            git_commit(f"experiment {i + 1}")

            output = run_evaluate()
            metrics = parse_metrics(output)
            sharpe = metrics.get("sharpe_ratio", -999.0)
            crashed = not metrics or "final_equity" not in metrics
            status = "crash" if crashed else ("keep" if sharpe > best_sharpe else "discard")

            append_result(git_short_hash(), metrics, status, f"iteration {i + 1}")
            log(f"Metrics: {metrics} -> {status}")

            if status == "keep":
                best_sharpe = sharpe
                baseline_output = output
            elif status == "discard":
                git_reset()
            elif status == "crash":
                git_reset()
        except Exception as e:
            log(f"Iteration failed: {e}", "ERROR")
            try:
                git_reset()
            except Exception:
                pass


if __name__ == "__main__":
    main()
