import unittest
from pathlib import Path


SCRIPT = Path("routeros/dns-sentinel.rsc")


class RouterOSContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SCRIPT.read_text(encoding="utf-8")

    def test_defines_watchdog_functions_and_state(self):
        for name in ("dnsSentinelProbe", "dnsSentinelApplyStage", "dnsSentinelMain"):
            self.assertIn(f":global {name} do=", self.text)
        for name in (
            "dnsSentinelProbeStatus",
            "dnsSentinelProbeReason",
            "dnsSentinelFailCount",
            "dnsSentinelLastChange",
            "dnsSentinelStableSince",
            "dnsSentinelRetryDelay",
        ):
            self.assertIn(name, self.text)

    def test_function_calls_use_brackets(self):
        self.assertIn("[$dnsSentinelProbe]", self.text)
        self.assertIn("[$dnsSentinelApplyStage", self.text)
        self.assertIn("[$dnsSentinelMain]", self.text)

    def test_returns_have_empty_string_value(self):
        self.assertNotIn(":return\n", self.text)
        self.assertIn(':return ""', self.text)

    def test_main_is_called_without_masking_error_wrapper(self):
        self.assertNotIn("probe or apply failed", self.text)
        self.assertIn("[$dnsSentinelMain]", self.text)

    def test_has_exact_five_stage_configurations(self):
        self.assertIn('use-doh-server="https://dns.google/dns-query"', self.text)
        self.assertIn('use-doh-server="https://cloudflare-dns.com/dns-query"', self.text)
        self.assertIn('use-doh-server="" servers="1.1.1.1"', self.text)
        self.assertIn('use-doh-server="" servers="9.9.9.9"', self.text)
        self.assertIn('use-doh-server="" servers="77.88.8.8,77.88.8.1"', self.text)
        self.assertIn("verify-doh-cert=yes", self.text)
        self.assertIn("/ip dns get use-doh-server", self.text)
        self.assertIn("/ip dns get servers", self.text)

    def test_server_readback_uses_string_conversion(self):
        self.assertIn("[:tostr [/ip dns get servers]]", self.text)
        self.assertIn("77.88.8.8;77.88.8.1", self.text)

    def test_probe_is_fresh_and_checks_payload(self):
        self.assertIn(":rndstr", self.text)
        self.assertIn(".8.8.8.8.nip.io", self.text)
        self.assertIn(".1.1.1.1.sslip.io", self.text)
        self.assertIn("nonexistent-", self.text)
        self.assertIn(".example.com", self.text)
        self.assertIn('!= "8.8.8.8"', self.text)
        self.assertIn('!= "1.1.1.1"', self.text)
        for status in ("OK", "TIMEOUT", "TLS", "SUBSTITUTED", "UPLINK"):
            self.assertIn(f'"{status}"', self.text)

    def test_has_threshold_pauses_backoff_and_stage_skip(self):
        self.assertIn("< 3", self.text)
        self.assertIn("5m", self.text)
        self.assertIn("60m", self.text)
        self.assertIn("6h", self.text)
        self.assertIn("3h", self.text)
        self.assertIn("PLAIN_CLOUDFLARE", self.text)
        self.assertIn("PLAIN_QUAD9", self.text)
        self.assertIn("PLAIN_YANDEX", self.text)

    def test_does_not_modify_unrelated_configuration_or_cache(self):
        for forbidden in (
            "verify-doh-cert=no",
            "/ip dns cache flush",
            "forward-to=",
            "/ip route set",
            "/ip firewall",
            "/system reboot",
        ):
            self.assertNotIn(forbidden, self.text)

    def test_uplink_requires_dns_failure_not_only_icmp_loss(self):
        self.assertNotIn("no active default route and no IP probe response", self.text)
        error_branch = self.text.split(':if ($firstAnswer = "ERROR") do={', 1)[1].split(":return", 1)[0]
        self.assertIn("$ipReachable = 0", error_branch)
        self.assertIn("UPLINK", error_branch)

    def test_probe_does_not_use_fwd_or_static_names(self):
        probe = self.text.split(":global dnsSentinelProbe do=", 1)[1].split(":global dnsSentinelApplyStage do=", 1)[0]
        for name in ("youtube.com", "t.me", "dns.google", "cloudflare-dns.com"):
            self.assertNotIn(name, probe)


if __name__ == "__main__":
    unittest.main()
