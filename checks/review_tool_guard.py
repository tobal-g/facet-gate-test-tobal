#!/usr/bin/env python3
"""Claude PreToolUse hook restricting review reads to approved workspace paths."""

import json
import os
import sys
from pathlib import Path, PurePosixPath


ALLOWED_TOOLS = {"Read", "Grep", "Glob"}
ALLOWED_ROOTS = {
    "src", "test", "docs", "specs", "standards", "lib", ".facet-review-input"
}
ALLOWED_FILES = {"foundry.toml", "foundry.lock", ".gitmodules"}


def allowed_path(value, cwd):
    if not isinstance(value, str) or not value or "\x00" in value:
        return False
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = Path(cwd) / candidate
    try:
        relative = candidate.resolve().relative_to(Path(cwd).resolve())
    except (OSError, ValueError):
        return False
    return bool(relative.parts) and (
        relative.parts[0] in ALLOWED_ROOTS or relative.as_posix() in ALLOWED_FILES
    )


def allowed_tool_call(tool_name, tool_input, cwd):
    if tool_name not in ALLOWED_TOOLS or not isinstance(tool_input, dict):
        return False
    if tool_name == "Read":
        return allowed_path(tool_input.get("file_path"), cwd)

    search_path = tool_input.get("path")
    if not allowed_path(search_path, cwd):
        return False
    if tool_name == "Glob":
        pattern = tool_input.get("pattern")
        if not isinstance(pattern, str) or not pattern:
            return False
        pure = PurePosixPath(pattern)
        if pure.is_absolute() or ".." in pure.parts:
            return False
    return True


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("Facet review tool request was malformed.", file=sys.stderr)
        return 2
    cwd = payload.get("cwd") or os.environ.get("GITHUB_WORKSPACE") or os.getcwd()
    if not allowed_tool_call(payload.get("tool_name"), payload.get("tool_input"), cwd):
        print("Facet review tool request is outside the approved read-only inputs.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
