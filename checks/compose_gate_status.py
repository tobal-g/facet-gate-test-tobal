#!/usr/bin/env python3
"""Compose the single user-facing facet gate status from trusted job outputs."""

import argparse
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from validate_ai_review import load_rule_severities, validate_verdict


EXPECTED_CHECKS = {
    "check_diff_scope",
    "check_structure",
    "check_forbidden",
    "check_storage",
    "check_coverage",
}

RULE_RISKS = {
    "G": "The submission's approved scope or review provenance is not established.",
    "S": "The facet's authority is not presented in the required reviewable structure.",
    "A": "Controller authority may be reachable outside the approved access model.",
    "R": "Value movement is not proven to remain within its approved rate limits.",
    "V": "Custodied value is not proven to remain on an approved bounded path.",
    "ST": "Facet state may corrupt or alias Controller-owned storage.",
    "E": "The facet's observable interface is not consistent with repository requirements.",
    "D": "Maintainers lack authoritative integration or operational context.",
    "T": "The required behavioral evidence is incomplete.",
    "X": "The adversarial review could not establish a required security property.",
}

RULE_RISK_OVERRIDES = {
    "G-5": "Unfinished or debugging artifacts make the facet incomplete and not ready for security review.",
}


def as_bool(value):
    if value not in {"true", "false"}:
        raise ValueError(f"expected true or false, got {value!r}")
    return value == "true"


def safe_inline(value, maximum=180):
    value = str(value).replace("`", "").replace("\n", " ").replace("\r", " ")
    value = re.sub(r"\s+", " ", value).strip()[:maximum]
    return html.escape(value, quote=False).replace("@", "&#64;")


def rule_titles(path):
    text = Path(path).read_text()
    return {
        match.group(1): re.sub(r"`", "", match.group(2)).strip()
        for match in re.finditer(
            r"^### ([A-Z]+-[0-9]+) \([^\n]+\) - (.+)$",
            text.replace("—", "-"),
            re.MULTILINE,
        )
    }


def read_deterministic_report(path, head_sha, base_sha, merge_base):
    if not path or not Path(path).is_file():
        raise ValueError("deterministic report is missing")
    records = []
    for line in Path(path).read_text().splitlines():
        if line.strip():
            records.append(json.loads(line))
    checks = [record.get("check") for record in records]
    if len(checks) != len(set(checks)) or set(checks) != EXPECTED_CHECKS:
        raise ValueError("deterministic report is incomplete")
    findings = []
    for record in records:
        if (
            record.get("applicable") is not True
            or record.get("head_sha") != head_sha
            or record.get("base_sha") != base_sha
            or record.get("merge_base") != merge_base
        ):
            raise ValueError("deterministic report provenance is invalid")
        if not isinstance(record.get("findings"), list):
            raise ValueError("deterministic report has invalid findings")
        for finding in record["findings"]:
            if not isinstance(finding, dict):
                raise ValueError("deterministic report has a malformed finding")
            if not all(
                isinstance(finding.get(key), str)
                for key in ("rule", "severity", "path", "message")
            ):
                raise ValueError("deterministic finding is incomplete")
            findings.append(finding)
    return findings


def read_ai_report(path, head_sha, base_sha, merge_base, requested_model, rulebook):
    if not path or not Path(path).is_file():
        raise ValueError("adversarial review report is missing")
    report = json.loads(Path(path).read_text())
    if (
        not isinstance(report, dict)
        or report.get("head_sha") != head_sha
        or report.get("base_sha") != base_sha
        or report.get("merge_base") != merge_base
        or report.get("requested_model") != requested_model
        or not isinstance(report.get("initialized_models"), list)
        or not all(isinstance(model, str) for model in report["initialized_models"])
        or not isinstance(report.get("observed_models"), list)
        or not all(isinstance(model, str) for model in report["observed_models"])
        or not isinstance(report.get("model_variation"), bool)
    ):
        raise ValueError("adversarial review report is stale or malformed")
    if report.get("status") not in {"pass", "fail", "error"}:
        raise ValueError("adversarial review status is invalid")
    if report["status"] in {"pass", "fail"}:
        if not report["initialized_models"] or not report["observed_models"]:
            raise ValueError("adversarial review model evidence is missing")
        expected_variation = (
            report["initialized_models"] != [requested_model]
            or report["observed_models"] != [requested_model]
        )
        if report["model_variation"] is not expected_variation:
            raise ValueError("adversarial review model variation is inconsistent")
        violations = report.get("violations")
        if not isinstance(violations, list) or not all(
            isinstance(violation, dict) for violation in violations
        ):
            raise ValueError("adversarial review violations are malformed")
        verdict = validate_verdict(
            json.dumps(
                {
                    "violations": [
                        {key: value for key, value in violation.items() if key != "severity"}
                        for violation in violations
                    ],
                    "notes": report.get("notes"),
                    "summary": report.get("summary"),
                }
            ),
            load_rule_severities(rulebook),
        )
        if (report["status"] == "pass") != (len(verdict["violations"]) == 0):
            raise ValueError("adversarial review status contradicts its findings")
        report.update(verdict)
    elif not isinstance(report.get("error"), str):
        raise ValueError("adversarial review error is malformed")
    return report


def render_model_usage(report):
    requested = safe_inline(report["requested_model"])
    initialized = ", ".join(
        f"`{safe_inline(model)}`" for model in report["initialized_models"]
    )
    observed = ", ".join(f"`{safe_inline(model)}`" for model in report["observed_models"])
    initialized = initialized or "unavailable"
    observed = observed or "unavailable"
    suffix = (
        " Fallback or resolved model identifiers were used."
        if report["model_variation"]
        else ""
    )
    return (
        f"**Model:** requested `{requested}`; initialized {initialized}; "
        f"observed {observed}.{suffix}"
    )


def render_mechanical_findings(findings, titles):
    grouped = defaultdict(set)
    for finding in findings:
        grouped[(finding["rule"], finding["message"])].add(finding["path"])
    lines = []
    for rule, message in sorted(grouped):
        prefix = rule.split("-", 1)[0]
        title = titles.get(rule, "Rulebook requirement")
        risk = RULE_RISK_OVERRIDES.get(rule, RULE_RISKS.get(prefix, RULE_RISKS["X"]))
        paths = ", ".join(
            f"`{safe_inline(path)}`" for path in sorted(grouped[(rule, message)])[:4]
        )
        extra = len(grouped[(rule, message)]) - 4
        if extra > 0:
            paths += f", and {extra} more"
        requirement = safe_inline(message, 280)
        if requirement[-1:] not in ".!?":
            requirement += "."
        lines.append(
            f"- **{rule} {safe_inline(title)}** ({paths}): "
            f"**Requirement:** {requirement} **Why it blocks:** {risk}"
        )
    return lines


def render_ai_findings(report):
    lines = []
    for finding in report.get("violations", []):
        location = safe_inline(finding["file"])
        if finding.get("line"):
            location += f":{finding['line']}"
        lines.append(
            f"- **[{finding['severity'].upper()}] {finding['rule']}** `{location}`: "
            f"{safe_inline(finding['requirement'], 280)} "
            f"**Why it blocks:** {safe_inline(finding['risk'], 280)}"
        )
    return lines


def compose(args):
    facet = as_bool(args.facet)
    gate_related = as_bool(args.gate_related)
    same_repo = as_bool(args.same_repo)
    short_sha = args.head_sha[:12]
    header = [
        "<!-- facet-gate-status -->",
        "## Facet Gate: {status}",
        "",
        f"**Commit:** `{short_sha}` | **Base:** `{args.base_sha[:12]}` | [workflow run]({args.run_url})",
    ]

    if args.detect_result != "success":
        status = "FAIL"
        body = header + [
            "**Stage:** Change detection",
            "",
            "The gate could not determine whether this commit changes facet authority. Missing detection evidence cannot approve a submission.",
        ]
        return status, facet, body

    if not facet:
        if gate_related and args.selftest_result != "success":
            status = "FAIL"
            body = header + [
                "**Stage:** Gate integrity",
                "",
                "The seeded-defect self-test failed. Mechanical enforcement is not proven to retain its required coverage.",
            ]
        else:
            status = "PASS"
            body = header + [
                "**Stage:** Not applicable",
                "",
                "No non-shared facet source changed. No adversarial facet review is required for this commit.",
            ]
        return status, facet, body

    if not same_repo:
        status = "FAIL"
        body = header + [
            "**Stage:** Adversarial review",
            "",
            "The required Claude review is unavailable for fork PRs. A missing review cannot approve a facet.",
        ]
        return status, facet, body

    try:
        mechanical_findings = read_deterministic_report(
            args.deterministic_report,
            args.head_sha,
            args.base_sha,
            args.merge_base,
        )
    except (OSError, ValueError, json.JSONDecodeError):
        mechanical_findings = None

    if args.deterministic_result != "success" or mechanical_findings is None or mechanical_findings:
        status = "FAIL"
        body = header + ["**Stage:** Mechanical requirements", ""]
        if mechanical_findings:
            body.extend(render_mechanical_findings(mechanical_findings, rule_titles(args.rulebook)))
        else:
            body.append(
                "Required deterministic evidence is missing or invalid. The facet's mechanical requirements are not proven."
            )
        body.extend(["", "Claude adversarial review did not run because mechanical requirements are incomplete."])
        return status, facet, body

    if args.selftest_result != "success":
        status = "FAIL"
        body = header + [
            "**Stage:** Gate integrity",
            "",
            "The seeded-defect self-test failed. Mechanical enforcement is not proven to retain its required coverage.",
            "",
            "Claude adversarial review did not run because gate integrity is incomplete.",
        ]
        return status, facet, body

    try:
        ai_report = read_ai_report(
            args.ai_report,
            args.head_sha,
            args.base_sha,
            args.merge_base,
            args.requested_model,
            args.rulebook,
        )
    except (OSError, ValueError, json.JSONDecodeError):
        ai_report = None

    if ai_report is None or ai_report["status"] == "error":
        status = "FAIL"
        body = header + [
            "**Stage:** Adversarial review",
            "",
            "Required Claude review evidence is missing, malformed, or unavailable. A missing review cannot approve a facet.",
        ]
        if ai_report is not None:
            body.extend(["", render_model_usage(ai_report)])
        return status, facet, body

    if ai_report["status"] == "fail" or ai_report.get("violations"):
        status = "FAIL"
        body = header + [
            "**Stage:** Adversarial review",
            "",
            f"**Summary:** {safe_inline(ai_report['summary'], 280)}",
            "",
            *render_ai_findings(ai_report),
            "",
            render_model_usage(ai_report),
        ]
    elif args.ai_result == "success":
        status = "PASS"
        body = header + [
            "**Stage:** Automated gate complete",
            "",
            "Mechanical checks, seeded-defect self-tests, and the Claude adversarial review passed for this commit.",
            "",
            render_model_usage(ai_report),
            "",
            "Human maintainer review is still required.",
        ]
    else:
        status = "FAIL"
        body = header + [
            "**Stage:** Adversarial review",
            "",
            "Required Claude review evidence is incomplete. A missing review cannot approve a facet.",
        ]

    notes = ai_report.get("notes", [])
    if notes:
        body.extend(["", "<details><summary>Review notes (non-blocking)</summary>", ""])
        body.extend(f"- {safe_inline(note, 280)}" for note in notes)
        body.extend(["", "</details>"])
    return status, facet, body


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--facet", required=True)
    parser.add_argument("--gate-related", required=True)
    parser.add_argument("--same-repo", required=True)
    parser.add_argument("--detect-result", required=True)
    parser.add_argument("--deterministic-result", required=True)
    parser.add_argument("--selftest-result", required=True)
    parser.add_argument("--ai-result", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--merge-base", required=True)
    parser.add_argument("--requested-model", default="claude-fable-5")
    parser.add_argument("--run-url", required=True)
    parser.add_argument("--rulebook", default="standards/FACET_RULEBOOK.md")
    parser.add_argument("--deterministic-report")
    parser.add_argument("--ai-report")
    parser.add_argument("--comment-output", required=True)
    parser.add_argument("--status-output", required=True)
    args = parser.parse_args()

    status, facet, body = compose(args)
    rendered = "\n".join(line.replace("{status}", status) for line in body) + "\n"
    Path(args.comment_output).write_text(rendered)
    Path(args.status_output).write_text(
        json.dumps(
            {
                "conclusion": "pass" if status == "PASS" else "fail",
                "facet": facet,
                "status": status,
            },
            indent=2,
        )
        + "\n"
    )
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
