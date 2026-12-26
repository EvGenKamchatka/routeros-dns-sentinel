import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.check_public import scan


class PublicScannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_allows_public_resolvers_and_documentation_addresses(self):
        path = self.write(
            "README.md",
            "8.8.8.8 1.1.1.1 9.9.9.9 77.88.8.8 77.88.8.1\n"
            "router-a 192.0.2.10 198.51.100.20 203.0.113.30\n",
        )
        self.assertEqual([], scan([path]))

    def test_rejects_private_address(self):
        path = self.write("config.rsc", "/ip address add address=10.23.45." + "67/24\n")
        self.assertEqual("private-address", scan([path])[0].rule)

    def test_rejects_router_identity(self):
        path = self.write("config.rsc", '/system identity set name="Secret-Site-Router"\n')
        self.assertEqual("router-identity", scan([path])[0].rule)

    def test_rejects_secret_assignment(self):
        for index, text in enumerate(
            ('preshared-' + 'key="do-not-publish"', 'pass' + 'word="do-not-publish"')
        ):
            with self.subTest(text=text):
                path = self.write(f"secret-{index}.rsc", text + "\n")
                self.assertEqual("secret", scan([path])[0].rule)

    def test_rejects_vpn_endpoint(self):
        path = self.write(
            "vpn.rsc",
            "/interface wireguard peers add end" + "point=vpn.example-private.test:51820\n",
        )
        self.assertEqual("vpn-endpoint", scan([path])[0].rule)

    def test_rejects_dns_log(self):
        path = self.write("dns.log", "dns,debug res" + "olved internal.example\n")
        self.assertEqual("dns-log", scan([path])[0].rule)

    def test_ignores_local_profiles_logs_and_git_metadata(self):
        paths = [
            self.write(".git/config", "synthetic\n"),
            self.write("routeros/config.local.rsc", "synthetic\n"),
            self.write("profiles/local-secret.rsc", "synthetic\n"),
            self.write("snapshots/router.txt", "synthetic\n"),
            self.write("logs/dns.txt", "dns,debug resolved internal.example\n"),
            self.write(".env", "synthetic\n"),
        ]
        self.assertEqual([], scan(paths))

    def test_inline_public_ok_allows_only_marked_synthetic_fixture(self):
        marked = self.write(
            "marked.rsc",
            'password="synthetic-fixture" # public-ok: test fixture\n',
        )
        unmarked = self.write("unmarked.rsc", 'pass' + 'word="synthetic-fixture"\n')
        self.assertEqual([], scan([marked]))
        self.assertEqual("secret", scan([unmarked])[0].rule)

    def test_cli_returns_zero_on_clean_and_one_on_violation(self):
        clean = self.write("clean/README.md", "8.8.8.8 and 192.0.2.1\n")
        with self.subTest("clean"):
            result = subprocess.run(
                [sys.executable, "tools/check_public.py", str(clean.parent)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        with self.subTest("violation"):
            self.write("clean/secret.rsc", 'pass' + 'word="do-not-publish"\n')
            result = subprocess.run(
                [sys.executable, "tools/check_public.py", str(clean.parent)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(1, result.returncode)
            self.assertNotIn("do-not-publish", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
