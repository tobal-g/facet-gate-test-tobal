#!/usr/bin/env python3
"""Validate the facet review verdict and record the models actually used."""

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path, PurePosixPath

from review_tool_guard import allowed_tool_call


EXPECTED_KEYS = {"violations", "notes", "summary"}
VIOLATION_KEYS = {"rule", "file", "line", "requirement", "risk", "stage"}
STAGES = {"spec", "implementation", "testing", "documentation", "adversarial-review"}


def load_rule_severities(path):
    text = Path(path).read_text()
    return {
        match.group(1): match.group(2).lower()
        for match in re.finditer(
            r"^### ([A-Z]+-[0-9]+) \((CRITICAL|HIGH|MEDIUM)(?:,|\))",
            text,
            re.MULTILINE,
        )
    }


def validate_text(value, field, maximum):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    if len(value) > maximum:
        raise ValueError(f"{field} exceeds {maximum} characters")
    if "```" in value or "\x00" in value:
        raise ValueError(f"{field} contains prohibited formatting")
    return value.strip()


def validate_path(value):
    value = validate_text(value, "violation.file", 300)
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\n" in value or "\r" in value:
        raise ValueError("violation.file must be a repository-relative path")
    return value


def validate_model_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,200}", value):
        raise ValueError("Claude execution metadata has an invalid model identifier")
    return value


def validate_execution(path, requested_model, workspace):
    if not path or not Path(path).is_file():
        raise ValueError("Claude execution metadata is missing")
    messages = json.loads(Path(path).read_text())
    if not isinstance(messages, list) or not all(
        isinstance(message, dict)
        and isinstance(message.get("type"), str)
        and bool(message["type"])
        for message in messages
    ):
        raise ValueError("Claude execution metadata is malformed")
    validate_model_id(requested_model)

    init_models = [
        validate_model_id(message.get("model"))
        for message in messages
        if message.get("type") == "system"
        and message.get("subtype") == "init"
    ]
    if len(init_models) != 1:
        raise ValueError("Claude execution metadata has no unique initialization model")

    result_messages = [
        message
        for message in messages
        if message.get("type") == "result"
    ]
    if len(result_messages) != 1:
        raise ValueError("Claude execution metadata has no unique result")
    result = result_messages[0]
    if result.get("subtype") != "success" or result.get("is_error") is not False:
        raise ValueError("Claude execution did not finish successfully")
    model_usage = result.get("modelUsage", result.get("model_usage"))
    if not isinstance(model_usage, dict) or not model_usage:
        raise ValueError("Claude execution metadata has no model usage")
    observed_models = sorted(validate_model_id(model) for model in model_usage)
    for model in observed_models:
        usage = model_usage[model]
        if not isinstance(usage, dict):
            raise ValueError("Claude model usage is malformed")
        output_tokens = usage.get("outputTokens", usage.get("output_tokens"))
        if (
            not isinstance(output_tokens, (int, float))
            or isinstance(output_tokens, bool)
            or not math.isfinite(output_tokens)
            or output_tokens <= 0
        ):
            raise ValueError("Claude model usage has no positive output-token count")

    for message in messages:
        if message.get("type") != "assistant":
            continue
        assistant_message = message.get("message")
        if not isinstance(assistant_message, dict):
            raise ValueError("Claude assistant message is malformed")
        content = assistant_message.get("content")
        if not isinstance(content, list):
            raise ValueError("Claude assistant message is malformed")
        for block in content:
            if (
                not isinstance(block, dict)
                or not isinstance(block.get("type"), str)
                or not block["type"]
            ):
                raise ValueError("Claude assistant content is malformed")
            if block.get("type") != "tool_use":
                continue
            if not allowed_tool_call(block.get("name"), block.get("input"), workspace):
                raise ValueError("Claude used a tool outside the approved review inputs")

    return {
        "initialized_models": init_models,
        "observed_models": observed_models,
        "model_variation": init_models != [requested_model] or observed_models != [requested_model],
    }


def validate_verdict(raw, rule_severities):
    try:
        verdict = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Claude verdict is not valid JSON") from exc
    if not isinstance(verdict, dict) or set(verdict) != EXPECTED_KEYS:
        raise ValueError("Claude verdict has an invalid top-level shape")

    summary = validate_text(verdict["summary"], "summary", 280)
    notes = verdict["notes"]
    if not isinstance(notes, list) or len(notes) > 5:
        raise ValueError("notes must be an array with at most 5 entries")
    notes = [validate_text(note, "note", 280) for note in notes]

    violations = verdict["violations"]
    if not isinstance(violations, list) or len(violations) > 20:
        raise ValueError("violations must be an array with at most 20 entries")
    validated = []
    seen = set()
    for item in violations:
        if not isinstance(item, dict) or set(item) != VIOLATION_KEYS:
            raise ValueError("a violation has an invalid shape")
        rule = item["rule"]
        if rule not in rule_severities:
            raise ValueError(f"unknown rule ID: {rule}")
        line = item["line"]
        if line is not None and (not isinstance(line, int) or isinstance(line, bool) or line < 1):
            raise ValueError("violation.line must be null or a positive integer")
        stage = item["stage"]
        if stage not in STAGES:
            raise ValueError(f"invalid violation stage: {stage}")
        finding = {
            "rule": rule,
            "severity": rule_severities[rule],
            "file": validate_path(item["file"]),
            "line": line,
            "requirement": validate_text(item["requirement"], "violation.requirement", 280),
            "risk": validate_text(item["risk"], "violation.risk", 280),
            "stage": stage,
        }
        fingerprint = tuple(finding.values())
        if fingerprint in seen:
            raise ValueError("duplicate violations are not allowed")
        seen.add(fingerprint)
        validated.append(finding)
    return {"violations": validated, "notes": notes, "summary": summary}


def evaluate(raw, execution_file, action_outcome, requested_model, rulebook, head_sha,
             base_sha, merge_base, workspace):
    base = {
        "head_sha": head_sha,
        "base_sha": base_sha,
        "merge_base": merge_base,
        "requested_model": requested_model,
        "initialized_models": [],
        "observed_models": [],
        "model_variation": False,
    }
    try:
        if action_outcome != "success":
            raise ValueError("Claude review action did not complete successfully")
        base.update(validate_execution(execution_file, requested_model, workspace))
        verdict = validate_verdict(raw, load_rule_severities(rulebook))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {
            **base,
            "status": "error",
            "summary": "Required adversarial review evidence is unavailable or invalid.",
            "error": str(exc),
            "violations": [],
            "notes": [],
        }
    return {
        **base,
        "status": "fail" if verdict["violations"] else "pass",
        **verdict,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execution-file")
    parser.add_argument("--action-outcome", required=True)
    parser.add_argument("--requested-model", required=True)
    parser.add_argument("--rulebook", default="standards/FACET_RULEBOOK.md")
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--merge-base", required=True)
    parser.add_argument("--workspace", default=".")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    report = evaluate(
        os.environ.get("RESULT", ""),
        args.execution_file,
        args.action_outcome,
        args.requested_model,
        args.rulebook,
        args.head_sha,
        args.base_sha,
        args.merge_base,
        args.workspace,
    )
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(f"Claude review validation status: {report['status']}")
    print(f"Claude requested model: {report['requested_model']}")
    print(f"Claude initialized model: {', '.join(report['initialized_models']) or 'unavailable'}")
    print(f"Claude observed model usage: {', '.join(report['observed_models']) or 'unavailable'}")
    if report["model_variation"]:
        print("::warning::Claude used fallback or resolved model identifiers; see model usage above.")
    if report["status"] == "error":
        print(f"Claude review validation error: {report['error']}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
