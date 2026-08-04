import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_adversarial_review import load_review_config


ROOT = Path(__file__).resolve().parent.parent
RENDERER = ROOT / "checks/render_facet_gate_comment.js"


def render(verdict: dict) -> str:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as fixture:
        json.dump(verdict, fixture)
        fixture.flush()
        return subprocess.run(
            ["node", str(RENDERER), fixture.name],
            cwd=ROOT,
            check=True,
            text=True,
            capture_output=True,
        ).stdout


class FacetGateCommentTests(unittest.TestCase):
    def test_failed_comment_formatting(self):
        comment = render(
            {
                "violations": [
                    {
                        "rule": "G-2",
                        "severity": "critical",
                        "file": "test/unit/rate-limits/RateLimitHelpers.t.sol",
                        "line": 19,
                        "title": "Unit test is outside the permitted facet submission paths",
                        "description": "This shared rate-limit helper test is not owned by the submitted facet.",
                    },
                    {
                        "rule": "ST-2",
                        "severity": "high",
                        "file": "src/facets/example/ExampleFacet.sol",
                        "line": 42,
                        "title": "Storage namespace overlaps an existing facet",
                        "description": "The declared slot aliases storage already used by another facet.",
                    },
                ],
                "notes": ["The integration document may need a clearer seeding sequence."],
                "summary": "Two confirmed violations were found.",
            }
        )
        self.assertTrue(comment.startswith("<!-- facet-gate-verdict -->\n"))
        self.assertIn("## Facet Gate: FAIL", comment)
        self.assertIn("### Unit test is outside the permitted facet submission paths", comment)
        self.assertIn("This shared rate-limit helper test is not owned by the submitted facet.", comment)
        self.assertIn("### Storage namespace overlaps an existing facet", comment)
        self.assertIn("The declared slot aliases storage already used by another facet.", comment)
        self.assertIn("<details><summary>Unconfirmed notes</summary>", comment)
        self.assertIn("The integration document may need a clearer seeding sequence.", comment)
        self.assertNotIn("Two confirmed violations were found.", comment)
        self.assertNotRegex(comment, r"(?i)\b(critical|high|medium)\b")
        self.assertNotRegex(comment, r"\b(?:G|ST)-\d+\b")
        self.assertNotIn("test/unit/rate-limits/RateLimitHelpers.t.sol", comment)
        self.assertNotIn(":19", comment)

    def test_passing_comment_formatting(self):
        comment = render(
            {
                "violations": [],
                "notes": ["Confirm the deployment block before the final governance spell."],
                "summary": "No concrete issues were found.",
            }
        )
        self.assertIn("## Facet Gate: PASS", comment)
        self.assertIn("**Summary:** No concrete issues were found.", comment)
        self.assertIn("_No confirmed issues._", comment)
        self.assertIn("<details><summary>Unconfirmed notes</summary>", comment)
        self.assertIn("Confirm the deployment block before the final governance spell.", comment)
        self.assertNotRegex(comment, r"(?i)\b(critical|high|medium|severity)\b")
        self.assertIsNone(re.search(r"\b(?:G|S|A|R|V|ST|E|D|T|X)-\d+\b", comment))

    def test_structured_output_contract(self):
        _, _, schema = load_review_config()
        item = schema["properties"]["violations"]["items"]
        self.assertEqual(
            set(item["required"]),
            {"rule", "severity", "file", "title", "description"},
        )
        self.assertEqual(item["properties"]["title"], {"type": "string"})
        self.assertEqual(item["properties"]["description"], {"type": "string"})
        self.assertEqual(item["properties"]["rule"], {"type": "string"})
        self.assertEqual(item["properties"]["file"], {"type": "string"})
        self.assertEqual(item["properties"]["severity"]["enum"], ["critical", "high", "medium"])
        self.assertNotIn("line", item["required"])
        self.assertEqual(schema["properties"]["summary"], {"type": "string"})
        self.assertIn("summary", schema["required"])


if __name__ == "__main__":
    unittest.main()
