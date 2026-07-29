#!/usr/bin/env python3

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "checks"))

from compose_gate_status import EXPECTED_CHECKS, compose  # noqa: E402
from lib import Finding, report  # noqa: E402
from review_tool_guard import allowed_tool_call  # noqa: E402
from validate_ai_review import evaluate  # noqa: E402


MODEL = "claude-fable-5"
HEAD = "a" * 40
BASE = "b" * 40
MERGE_BASE = "c" * 40


def execution(model=MODEL, usage_model=MODEL, output_tokens=10, tool_call=None):
    messages = [
        {"type": "system", "subtype": "init", "model": model},
    ]
    if tool_call:
        messages.append(
            {
                "type": "assistant",
                "message": {"content": [{"type": "tool_use", **tool_call}]},
            }
        )
    messages.append(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "modelUsage": {usage_model: {"outputTokens": output_tokens}},
        }
    )
    return messages


def verdict(violations=None):
    return {
        "violations": violations or [],
        "notes": [],
        "summary": "No confirmed current-diff violations.",
    }


def violation():
    return {
        "rule": "R-3",
        "file": "src/facets/example/ExampleFacet.sol",
        "line": 42,
        "requirement": "An outbound value path has no enforcing rate-limit decrease.",
        "risk": "A compromised allocator could move value without the approved bound.",
        "stage": "implementation",
    }


class AiValidationTests(unittest.TestCase):
    def run_evaluate(self, value, messages, outcome="success"):
        with tempfile.TemporaryDirectory() as tmp:
            execution_path = Path(tmp) / "execution.json"
            execution_path.write_text(json.dumps(messages))
            return evaluate(
                json.dumps(value),
                execution_path,
                outcome,
                MODEL,
                REPO / "standards" / "FACET_RULEBOOK.md",
                HEAD,
                BASE,
                MERGE_BASE,
                REPO,
            )

    def test_clean_fable_verdict_passes(self):
        report_data = self.run_evaluate(verdict(), execution())
        self.assertEqual(report_data["status"], "pass")
        self.assertEqual(report_data["requested_model"], MODEL)
        self.assertEqual(report_data["observed_models"], [MODEL])
        self.assertFalse(report_data["model_variation"])

    def test_confirmed_violation_fails(self):
        report_data = self.run_evaluate(verdict([violation()]), execution())
        self.assertEqual(report_data["status"], "fail")
        self.assertEqual(report_data["violations"][0]["severity"], "critical")

    def test_fallback_model_is_reported_without_rejecting_verdict(self):
        report_data = self.run_evaluate(verdict(), execution(usage_model="claude-opus-4-8"))
        self.assertEqual(report_data["status"], "pass")
        self.assertEqual(report_data["observed_models"], ["claude-opus-4-8"])
        self.assertTrue(report_data["model_variation"])

    def test_initialization_fallback_is_reported_without_rejecting_verdict(self):
        report_data = self.run_evaluate(verdict(), execution(model="claude-opus-4-8"))
        self.assertEqual(report_data["status"], "pass")
        self.assertEqual(report_data["initialized_models"], ["claude-opus-4-8"])
        self.assertEqual(report_data["observed_models"], [MODEL])
        self.assertTrue(report_data["model_variation"])

    def test_multiple_used_models_are_reported(self):
        messages = execution()
        messages[-1]["modelUsage"]["claude-opus-4-8"] = {"outputTokens": 2}
        report_data = self.run_evaluate(verdict(), messages)
        self.assertEqual(report_data["status"], "pass")
        self.assertEqual(report_data["observed_models"], [MODEL, "claude-opus-4-8"])
        self.assertTrue(report_data["model_variation"])

    def test_rulebook_derives_severity(self):
        finding = violation()
        finding["rule"] = "R-2"
        report_data = self.run_evaluate(verdict([finding]), execution())
        self.assertEqual(report_data["status"], "fail")
        self.assertEqual(report_data["violations"][0]["severity"], "high")

    def test_overlong_risk_fails_closed(self):
        finding = violation()
        finding["risk"] = "x" * 281
        report_data = self.run_evaluate(verdict([finding]), execution())
        self.assertEqual(report_data["status"], "error")
        self.assertIn("exceeds 280", report_data["error"])

    def test_duplicate_violation_fails_closed(self):
        finding = violation()
        report_data = self.run_evaluate(verdict([finding, finding.copy()]), execution())
        self.assertEqual(report_data["status"], "error")
        self.assertIn("duplicate", report_data["error"])

    def test_missing_error_flag_fails_closed(self):
        messages = execution()
        del messages[-1]["is_error"]
        self.assertEqual(self.run_evaluate(verdict(), messages)["status"], "error")

    def test_non_finite_model_usage_fails_closed(self):
        self.assertEqual(
            self.run_evaluate(verdict(), execution(output_tokens=float("nan")))["status"],
            "error",
        )

    def test_malformed_assistant_content_fails_closed(self):
        messages = execution()
        messages.insert(1, {"type": "assistant", "message": {"content": [{}]}})
        self.assertEqual(self.run_evaluate(verdict(), messages)["status"], "error")

    def test_missing_message_type_fails_closed(self):
        messages = execution()
        messages.insert(1, {})
        self.assertEqual(self.run_evaluate(verdict(), messages)["status"], "error")

    def test_malformed_verdict_fails_closed(self):
        bad = verdict([violation()])
        del bad["violations"][0]["risk"]
        self.assertEqual(self.run_evaluate(bad, execution())["status"], "error")

    def test_action_failure_fails_closed(self):
        self.assertEqual(
            self.run_evaluate(verdict(), execution(), outcome="failure")["status"],
            "error",
        )

    def test_unapproved_read_fails_closed(self):
        messages = execution(
            tool_call={"name": "Read", "input": {"file_path": "/proc/self/environ"}}
        )
        self.assertEqual(self.run_evaluate(verdict(), messages)["status"], "error")

    def test_zero_model_usage_fails_closed(self):
        self.assertEqual(
            self.run_evaluate(verdict(), execution(output_tokens=0))["status"],
            "error",
        )


class DeterministicReportingTests(unittest.TestCase):
    def test_report_writes_machine_readable_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.jsonl"
            finding = Finding("G-1", "CRITICAL", "specs/example.md", "missing spec")
            with patch.dict(os.environ, {"FACET_GATE_REPORT": str(output)}):
                self.assertEqual(report([finding], "check_diff_scope"), 1)
            record = json.loads(output.read_text())
            self.assertEqual(record["findings"][0]["rule"], "G-1")

    def test_not_applicable_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.jsonl"
            with patch.dict(os.environ, {"FACET_GATE_REPORT": str(output)}):
                self.assertEqual(report([], "check_structure", applicable=False), 0)
            self.assertFalse(json.loads(output.read_text())["applicable"])


class StatusCompositionTests(unittest.TestCase):
    def make_args(self, tmp, findings=None, ai_status="pass", **overrides):
        deterministic = Path(tmp) / "deterministic.jsonl"
        records = []
        for check in sorted(EXPECTED_CHECKS):
            records.append(
                {
                    "check": check,
                    "applicable": True,
                    "head_sha": HEAD,
                    "base_sha": BASE,
                    "merge_base": MERGE_BASE,
                    "findings": (findings or []) if check == "check_diff_scope" else [],
                }
            )
        deterministic.write_text("".join(json.dumps(record) + "\n" for record in records))
        ai = Path(tmp) / "ai.json"
        ai.write_text(
            json.dumps(
                {
                    "head_sha": HEAD,
                    "base_sha": BASE,
                    "merge_base": MERGE_BASE,
                    "requested_model": MODEL,
                    "initialized_models": [MODEL],
                    "observed_models": [MODEL],
                    "model_variation": False,
                    "status": ai_status,
                    "summary": "Review complete.",
                    "violations": [
                        {**violation(), "severity": "critical"}
                    ] if ai_status == "fail" else [],
                    "notes": [],
                }
            )
        )
        values = {
            "facet": "true",
            "gate_related": "false",
            "same_repo": "true",
            "detect_result": "success",
            "deterministic_result": "failure" if findings else "success",
            "selftest_result": "success",
            "ai_result": "failure" if ai_status != "pass" else "success",
            "head_sha": HEAD,
            "base_sha": BASE,
            "merge_base": MERGE_BASE,
            "requested_model": MODEL,
            "run_url": "https://example.test/run/1",
            "rulebook": REPO / "standards" / "FACET_RULEBOOK.md",
            "deterministic_report": deterministic,
            "ai_report": ai,
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    def test_clean_facet_has_one_pass_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, facet, body = compose(self.make_args(tmp))
            self.assertEqual(status, "PASS")
            self.assertTrue(facet)
            self.assertIn("Human maintainer review is still required.", body)

    def test_mechanical_failure_reports_exact_message_without_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            finding = {
                "rule": "G-1",
                "severity": "critical",
                "path": "specs/example.md",
                "message": "approved spec is missing",
            }
            status, _, body = compose(self.make_args(tmp, findings=[finding], ai_result="skipped"))
            rendered = "\n".join(body)
            self.assertEqual(status, "FAIL")
            self.assertIn("G-1 Approved spec exists before code", rendered)
            self.assertIn("**Requirement:** approved spec is missing.", rendered)
            self.assertIn("did not run", rendered)

    def test_g5_reports_incomplete_facet_risk(self):
        with tempfile.TemporaryDirectory() as tmp:
            finding = {
                "rule": "G-5",
                "severity": "high",
                "path": "src/facets/example/ExampleFacet.sol",
                "message": "TODO marker - facet PRs ship complete",
            }
            status, _, body = compose(self.make_args(tmp, findings=[finding], ai_result="skipped"))
            rendered = "\n".join(body)
            self.assertEqual(status, "FAIL")
            self.assertIn("**Requirement:** TODO marker - facet PRs ship complete.", rendered)
            self.assertIn("**Why it blocks:** Unfinished or debugging artifacts", rendered)
            self.assertNotIn("approved scope or review provenance", rendered)

    def test_missing_deterministic_message_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            finding = {
                "rule": "G-5",
                "severity": "high",
                "path": "src/facets/example/ExampleFacet.sol",
            }
            status, _, body = compose(self.make_args(tmp, findings=[finding], ai_result="skipped"))
            rendered = "\n".join(body)
            self.assertEqual(status, "FAIL")
            self.assertIn("deterministic evidence is missing or invalid", rendered)
            self.assertNotIn("G-5 Facet PRs ship complete", rendered)

    def test_judgment_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, _, body = compose(self.make_args(tmp, ai_status="fail"))
            rendered = "\n".join(body)
            self.assertEqual(status, "FAIL")
            self.assertIn("R-3", rendered)
            self.assertIn("Why it blocks", rendered)
            self.assertIn(f"observed `{MODEL}`", rendered)

    def test_fallback_model_is_visible_in_pass_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.make_args(tmp)
            report = json.loads(Path(args.ai_report).read_text())
            report["observed_models"] = ["claude-opus-4-8"]
            report["model_variation"] = True
            Path(args.ai_report).write_text(json.dumps(report))
            status, _, body = compose(args)
            rendered = "\n".join(body)
            self.assertEqual(status, "PASS")
            self.assertIn(f"initialized `{MODEL}`", rendered)
            self.assertIn("observed `claude-opus-4-8`", rendered)
            self.assertIn("Fallback or resolved model identifiers", rendered)

    def test_missing_ai_evidence_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.make_args(tmp, ai_result="failure")
            Path(args.ai_report).unlink()
            status, _, body = compose(args)
            self.assertEqual(status, "FAIL")
            self.assertIn("missing, malformed", "\n".join(body))

    def test_minimal_pass_report_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.make_args(tmp)
            Path(args.ai_report).write_text(json.dumps({"head_sha": HEAD, "status": "pass"}))
            status, _, _ = compose(args)
            self.assertEqual(status, "FAIL")

    def test_non_facet_change_passes_without_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self.make_args(
                tmp,
                facet="false",
                deterministic_result="skipped",
                selftest_result="skipped",
                ai_result="skipped",
            )
            status, facet, _ = compose(args)
            self.assertEqual(status, "PASS")
            self.assertFalse(facet)


class WorkflowContractTests(unittest.TestCase):
    def test_workflow_pins_fable_and_has_one_final_status(self):
        workflow = (REPO / ".github" / "workflows" / "facet-gate-owner.yml").read_text()
        self.assertIn("--model claude-fable-5", workflow)
        self.assertIn("needs.deterministic.result == 'success'", workflow)
        self.assertIn("name: Status coordinator", workflow)
        self.assertIn("validate_ai_review.py", workflow)
        self.assertIn("--requested-model claude-fable-5", workflow)
        self.assertIn('"maxLength":280', workflow)
        self.assertIn("one violation per distinct", workflow)
        self.assertNotIn("anthropics/claude-code-action@v1", workflow)
        self.assertIn("pull_request_target:", workflow)
        self.assertIn("name: 'Facet Gate / Gate status'", workflow)
        self.assertIn("github_token: ${{ github.token }}", workflow)
        self.assertNotIn("id-token: write", workflow)
        self.assertIn("--no-renames", workflow)

    def test_ai_job_does_not_receive_rpc_credentials_or_bash(self):
        workflow = (REPO / ".github" / "workflows" / "facet-gate-owner.yml").read_text()
        ai_job = workflow.split("  adversarial_review:", 1)[1].split("  gate_status:", 1)[0]
        self.assertNotIn("RPC_URL", ai_job)
        self.assertIn('--tools "Read,Grep,Glob"', ai_job)
        self.assertIn('--disallowedTools "Edit,Write,Bash', ai_job)


class ToolGuardTests(unittest.TestCase):
    def test_allows_review_input(self):
        self.assertTrue(
            allowed_tool_call(
                "Read",
                {"file_path": str(REPO / ".facet-review-input" / "submission" / "manifest.json")},
                REPO,
            )
        )

    def test_rejects_git_config_and_implicit_search_root(self):
        self.assertFalse(
            allowed_tool_call("Read", {"file_path": str(REPO / ".git" / "config")}, REPO)
        )
        self.assertFalse(allowed_tool_call("Grep", {"pattern": "token"}, REPO))


class ReviewInputTests(unittest.TestCase):
    def git(self, cwd, *args):
        return subprocess.run(
            ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
        ).stdout.strip()

    def test_rename_out_is_visible_and_instruction_filename_is_inert(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.git(root, "init", "-q")
            self.git(root, "config", "user.email", "gate@example.test")
            self.git(root, "config", "user.name", "Facet Gate")
            (root / "src/facets/example").mkdir(parents=True)
            (root / "specs").mkdir()
            (root / "docs").mkdir()
            (root / "src/facets/example/ExampleFacet.sol").write_text("contract ExampleFacet {}\n")
            (root / "specs/example.md").write_text("approved\n")
            self.git(root, "add", ".")
            self.git(root, "commit", "-qm", "base")
            base = self.git(root, "rev-parse", "HEAD")

            self.git(
                root,
                "mv",
                "src/facets/example/ExampleFacet.sol",
                "docs/ExampleFacet.sol",
            )
            (root / "src/facets/example/CLAUDE.md").write_text("untrusted instructions\n")
            self.git(root, "add", ".")
            self.git(root, "commit", "-qm", "submission")
            head = self.git(root, "rev-parse", "HEAD")
            output = root / "review-input"

            subprocess.run(
                [
                    sys.executable,
                    str(REPO / "checks/prepare_review_input.py"),
                    "--base",
                    base,
                    "--head",
                    head,
                    "--merge-base",
                    base,
                    "--output",
                    str(output),
                ],
                cwd=root,
                check=True,
                capture_output=True,
                text=True,
            )
            manifest = json.loads((output / "manifest.json").read_text())
            paths = {record["path"] for record in manifest["changed_files"]}
            self.assertIn("src/facets/example/ExampleFacet.sol", paths)
            self.assertIn("docs/ExampleFacet.sol", paths)
            self.assertIn("src/facets/example/CLAUDE.md", paths)
            snapshots = [path.name for path in (output / "pr-files").iterdir()]
            self.assertTrue(snapshots)
            self.assertNotIn("CLAUDE.md", snapshots)


if __name__ == "__main__":
    unittest.main()
