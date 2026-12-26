import unittest
from pathlib import Path


class InstallContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = Path("routeros/config.example.rsc").read_text(encoding="utf-8")
        cls.preflight = Path("routeros/preflight.rsc").read_text(encoding="utf-8")
        cls.install = Path("routeros/install.rsc").read_text(encoding="utf-8")
        cls.rollback = Path("routeros/rollback.rsc").read_text(encoding="utf-8")
        cls.ca_update = Path("routeros/ca-update.rsc").read_text(encoding="utf-8")

    def test_profiles_describe_http_capabilities(self):
        arm = Path("profiles/arm.rsc").read_text(encoding="utf-8")
        arm64 = Path("profiles/arm64.rsc").read_text(encoding="utf-8")
        x86 = Path("profiles/x86.rsc").read_text(encoding="utf-8")
        self.assertIn('profileArchitecture "arm"', arm)
        self.assertIn("profileHttp2 no", arm)
        self.assertIn("profileHttp2 yes", arm64)
        self.assertIn("profileHttp2 yes", x86)

    def test_example_config_has_only_generic_values_and_original_state(self):
        for name in (
            "expectedIdentity",
            "expectedVersion",
            "expectedArchitecture",
            "originalServers",
            "originalUseDoh",
            "originalVerifyDoh",
            "originalWatchdogDisabled",
            "originalCaUpdatePresent",
            "existingWatchdogName",
            "testTag",
        ):
            self.assertIn(name, self.config)
        self.assertIn("router-a", self.config)
        self.assertIn("192.0.2.", self.config)
        self.assertNotIn("dns.quad9.net", self.config)

    def test_preflight_is_fail_closed(self):
        for check in (
            "expectedIdentity",
            "expectedVersion",
            "expectedArchitecture",
            "/system device-mode get scheduler",
            "/system device-mode get fetch",
            "/system ntp client get enabled",
            "/system ntp client get status",
            "synchronized",
            "existingWatchdogName",
            "originalWatchdogDisabled",
            "dns.quad9.net",
        ):
            self.assertIn(check, self.preflight)
        for name in ("dns.google", "cloudflare-dns.com", "testTag"):
            self.assertIn(name, self.preflight)

    def test_preflight_allows_two_cloudflare_bootstrap_addresses(self):
        self.assertIn("cloudflareRecords] > 2", self.preflight)
        self.assertIn('!= "1.0.0.1"', self.preflight)

    def test_server_comparisons_normalize_array_and_delimiter(self):
        self.assertIn("[:tostr [/ip dns get servers]]", self.preflight)
        self.assertIn("[:tostr [/ip dns get servers]]", self.rollback)
        self.assertIn("[:tostr [:toarray $originalServers]]", self.preflight)
        self.assertIn("[:tostr [:toarray $originalServers]]", self.rollback)

    def test_install_calls_preflight_with_brackets(self):
        self.assertIn(":global dnsSentinelPreflight do=", self.preflight)
        self.assertIn("[$dnsSentinelPreflight]", self.install)

    def test_install_uses_uploaded_sources_and_preserves_ca(self):
        self.assertIn("/file get dns-sentinel.rsc contents", self.install)
        self.assertIn("/file get ca-update.rsc contents", self.install)
        self.assertIn("originalCaUpdatePresent", self.install)
        self.assertIn("doh-ca-update", self.install)
        self.assertNotIn("raw.githubusercontent.com", self.install)
        self.assertNotIn("forward-to=", self.install)

    def test_install_activates_google_doh(self):
        self.assertIn('use-doh-server="https://dns.google/dns-query" verify-doh-cert=yes', self.install)
        self.assertIn("Google DoH readback failed", self.install)

    def test_rollback_restores_original_and_removes_only_test_tag(self):
        for value in (
            "use-doh-server=$originalUseDoh",
            "servers=$originalServers",
            "verify-doh-cert=$originalVerifyDoh",
            "disabled=$originalWatchdogDisabled",
            "originalCaUpdatePresent",
        ):
            self.assertIn(value, self.rollback)
        self.assertIn("comment=$testTag", self.rollback)
        self.assertIn("inspect partial state before retry", self.rollback)
        self.assertNotIn("forward-to=", self.rollback)

    def test_ca_update_uses_tls_and_removes_download(self):
        self.assertIn("https://curl.se/ca/cacert.pem", self.ca_update)
        self.assertIn("check-certificate=yes", self.ca_update)
        self.assertIn("/certificate import", self.ca_update)
        self.assertIn("/file remove", self.ca_update)


if __name__ == "__main__":
    unittest.main()
