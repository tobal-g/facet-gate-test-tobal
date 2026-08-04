#!/usr/bin/env python3
"""Run the CI adversarial review for an exact base/head pair and preview its comment."""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/facet-gate.yml"
BASE_EXPRESSION = "${{ github.event.pull_request.base.sha }}"
RPC_VARIABLES = {"MAINNET_RPC_URL", "BASE_RPC_URL", "AVALANCHE_RPC_URL"}
LOCAL_ALLOWED_TOOLS = (
    "Read,Grep,Glob,Bash(git diff:*),Bash(git show:*),"
    "Bash(git log:*),Bash(git merge-base:*)"
)


def _git_environment() -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
    }


def _claude_environment() -> dict[str, str]:
    environment = os.environ.copy()
    for variable in RPC_VARIABLES | {"GITHUB_TOKEN", "GH_TOKEN"}:
        environment.pop(variable, None)
    return environment


def _literal_block(text: str, key: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped == f"{key}: |":
            indent = len(line) - len(stripped)
            block = []
            for candidate in lines[index + 1 :]:
                candidate_indent = len(candidate) - len(candidate.lstrip())
                if candidate.strip() and candidate_indent <= indent:
                    break
                block.append(candidate)
            return textwrap.dedent("\n".join(block)).strip()
    raise ValueError(f"missing {key!r} literal block in {WORKFLOW}")


def load_review_config() -> tuple[str, list[str], dict]:
    workflow = WORKFLOW.read_text()
    prompt = _literal_block(workflow, "prompt")
    remote_arguments = shlex.split(_literal_block(workflow, "claude_args"))
    try:
        schema_index = remote_arguments.index("--json-schema") + 1
        schema = json.loads(remote_arguments[schema_index])
    except (ValueError, IndexError, json.JSONDecodeError) as error:
        raise ValueError("workflow claude_args has no valid --json-schema") from error
    arguments = [
        "--max-turns",
        "50",
        "--allowedTools",
        LOCAL_ALLOWED_TOOLS,
        "--json-schema",
        json.dumps(schema, separators=(",", ":")),
    ]
    return prompt, arguments, schema


def _git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
        env=_git_environment(),
    )
    return result.stdout.strip()


def _revision(value: str) -> str:
    return _git("rev-parse", "--verify", f"{value}^{{commit}}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="exact base revision")
    parser.add_argument("--head", required=True, help="exact head revision")
    parser.add_argument("--output-dir", type=Path, help="directory for verdict.json and comment.md")
    args = parser.parse_args()

    if shutil.which("claude") is None:
        parser.error("claude is not on PATH")

    base = _revision(args.base)
    head = _revision(args.head)
    prompt, claude_args, _ = load_review_config()
    prompt = prompt.replace(BASE_EXPRESSION, base)
    prompt += (
        "\n\nLOCAL PREVIEW: Review the checked-out exact head. RPC URLs and Forge commands "
        "are unavailable; inspect read-only files only. This result is incomplete and predictive."
    )

    output_dir = args.output_dir or ROOT / ".facet-gate-preview" / f"{base[:12]}..{head[:12]}"
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    verdict_path = output_dir / "verdict.json"
    comment_path = output_dir / "comment.md"

    with tempfile.TemporaryDirectory(prefix="facet-gate-review-") as worktree:
        subprocess.run(
            ["git", "worktree", "add", "--detach", worktree, head],
            cwd=ROOT,
            check=True,
            env=_git_environment(),
        )
        try:
            subprocess.run(
                ["git", "submodule", "update", "--init", "--recursive"],
                cwd=worktree,
                check=True,
                env=_git_environment(),
            )
            completed = subprocess.run(
                [
                    "claude",
                    "--print",
                    "--output-format",
                    "json",
                    "--no-session-persistence",
                    *claude_args,
                    prompt,
                ],
                cwd=worktree,
                check=True,
                text=True,
                capture_output=True,
                env=_claude_environment(),
            )
        finally:
            subprocess.run(
                ["git", "worktree", "remove", "--force", worktree],
                cwd=ROOT,
                check=True,
                env=_git_environment(),
            )

    response = json.loads(completed.stdout)
    verdict = response["structured_output"]
    verdict_path.write_text(json.dumps(verdict, indent=2) + "\n")

    rendered = subprocess.run(
        ["node", str(ROOT / "checks/render_facet_gate_comment.js"), str(verdict_path)],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    ).stdout
    comment_path.write_text(rendered)

    print(f"Internal verdict: {verdict_path}")
    print(verdict_path.read_text(), end="")
    print(f"Prospective PR comment: {comment_path}")
    print(rendered, end="")
    print("Local Claude output is predictive, not authoritative; the model call is nondeterministic.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
