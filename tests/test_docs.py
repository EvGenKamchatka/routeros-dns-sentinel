import re
import unittest
from pathlib import Path


class DocumentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.english = Path("README.md").read_text(encoding="utf-8")
        cls.russian = Path("README.ru.md").read_text(encoding="utf-8")
        cls.commands = Path("docs/commands.md").read_text(encoding="utf-8")
        cls.verification = Path("docs/verification.md").read_text(encoding="utf-8")

    def test_readmes_have_exact_chain_and_yandex(self):
        for text in (self.english, self.russian):
            for value in (
                "Google DoH",
                "Cloudflare DoH",
                "1.1.1.1",
                "9.9.9.9",
                "77.88.8.8,77.88.8.1",
            ):
                self.assertIn(value, text)
            self.assertIn("docs/commands.md", text)

    def test_readmes_explain_arm_limits_and_no_false_verification(self):
        for text in (self.english, self.russian):
            self.assertIn("HTTP/1.1", text)
            self.assertIn("HTTP/2", text)
            self.assertIn("arm64", text)
            self.assertIn("x86", text)
            self.assertNotIn("verified on CHR", text.lower())
            self.assertNotIn("проверено на chr", text.lower())

    def test_command_reference_explains_what_and_why(self):
        for command in (
            "/system resource print",
            "/ip dns print",
            "/system scheduler print",
            "/import file-name",
            "/system script run",
            "verify-doh-cert=yes",
            "rollback.rsc",
        ):
            self.assertIn(command, self.commands)
        self.assertGreaterEqual(self.commands.count("Что делает:"), 8)
        self.assertGreaterEqual(self.commands.count("Зачем:"), 8)

    def test_verification_marks_unrun_chr_and_contains_smoke_steps(self):
        self.assertIn("NOT RUN", self.verification)
        self.assertIn("verbose=yes dry-run", self.verification)
        self.assertIn("rollback", self.verification)
        self.assertIn("SUBSTITUTED", self.verification)
        self.assertIn("UPLINK", self.verification)

    def test_local_markdown_links_exist(self):
        for document in Path(".").glob("**/*.md"):
            if ".superpowers" in document.parts or ".git" in document.parts:
                continue
            text = document.read_text(encoding="utf-8")
            for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", text):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                clean = target.split("#", 1)[0]
                if clean:
                    self.assertTrue((document.parent / clean).exists(), f"{document}: missing {clean}")

    def test_ci_runs_all_gates(self):
        workflow = Path(".github/workflows/check.yml").read_text(encoding="utf-8")
        self.assertIn("python -m unittest discover -s tests -v", workflow)
        self.assertIn("python tools/check_public.py .", workflow)
        self.assertIn("git diff --check", workflow)


if __name__ == "__main__":
    unittest.main()
