import unittest

from tools.sentinel_model import (
    Observation,
    ProbeKind,
    Sentinel,
    Stage,
    STATE_CONFIGS,
    capabilities,
    infer_stage,
)


class StateConfigTests(unittest.TestCase):
    def test_exact_chain_and_plain_servers(self):
        expected = [
            ("https://dns.google/dns-query", None),
            ("https://cloudflare-dns.com/dns-query", None),
            ("", "1.1.1.1"),
            ("", "9.9.9.9"),
            ("", "77.88.8.8,77.88.8.1"),
        ]
        self.assertEqual(expected, [STATE_CONFIGS[stage] for stage in Stage])

    def test_infer_stage_uses_actual_configuration(self):
        self.assertIs(Stage.GOOGLE_DOH, infer_stage("https://dns.google/dns-query", "1.1.1.1"))
        self.assertIs(Stage.CLOUDFLARE_DOH, infer_stage("https://cloudflare-dns.com/dns-query", "9.9.9.9"))
        self.assertIs(Stage.PLAIN_CLOUDFLARE, infer_stage("", "1.1.1.1"))
        self.assertIs(Stage.PLAIN_QUAD9, infer_stage("", "9.9.9.9"))
        self.assertIs(Stage.PLAIN_YANDEX, infer_stage("", "77.88.8.8,77.88.8.1"))
        self.assertIsNone(infer_stage("https://unknown.example/dns-query", "1.1.1.1"))

    def test_capabilities_use_architecture_and_version(self):
        self.assertTrue(capabilities("arm", "7.24.6 (long-term)").allowed)
        self.assertFalse(capabilities("arm", "7.24.6 (long-term)").http2)
        self.assertTrue(capabilities("arm64", "7.23").http2)
        self.assertTrue(capabilities("x86", "7.25").http2)
        self.assertFalse(capabilities("arm64", "7.22.1").http2)
        self.assertFalse(capabilities("mipsbe", "7.24.6").allowed)
        self.assertFalse(capabilities("unknown", "not-a-version").allowed)


class SentinelTests(unittest.TestCase):
    def observation(self, **changes):
        values = dict(
            stage=Stage.GOOGLE_DOH,
            probe=ProbeKind.TIMEOUT,
            now=10_000,
            failures=0,
            last_change=0,
            stable_since=0,
            retry_delay=0,
            cloudflare_plain_blocked_until=0,
        )
        values.update(changes)
        return Observation(**values)

    def test_no_transition_before_three_failures(self):
        decision = Sentinel().tick(self.observation(failures=1))
        self.assertFalse(decision.apply)
        self.assertEqual(2, decision.failures)
        self.assertEqual(60, decision.pause_seconds)

    def test_each_stage_falls_through_the_exact_chain(self):
        expected = [
            Stage.CLOUDFLARE_DOH,
            Stage.PLAIN_CLOUDFLARE,
            Stage.PLAIN_QUAD9,
            Stage.PLAIN_YANDEX,
        ]
        for stage, next_stage in zip(Stage, expected):
            with self.subTest(stage=stage):
                decision = Sentinel().tick(self.observation(stage=stage, failures=2))
                self.assertTrue(decision.apply)
                self.assertIs(next_stage, decision.stage)
                self.assertEqual(300, decision.pause_seconds)
                self.assertEqual(0, decision.failures)

    def test_success_resets_failure_counter(self):
        decision = Sentinel().tick(self.observation(probe=ProbeKind.OK, failures=2))
        self.assertFalse(decision.apply)
        self.assertEqual(0, decision.failures)

    def test_substitution_marks_cloudflare_plain_bad_for_six_hours(self):
        decision = Sentinel().tick(
            self.observation(stage=Stage.PLAIN_CLOUDFLARE, probe=ProbeKind.SUBSTITUTED, failures=2)
        )
        self.assertIs(Stage.PLAIN_QUAD9, decision.stage)
        self.assertEqual(10_000 + 21_600, decision.cloudflare_plain_blocked_until)
        later = Sentinel().tick(
            self.observation(
                stage=Stage.CLOUDFLARE_DOH,
                failures=2,
                now=20_000,
                cloudflare_plain_blocked_until=31_600,
            )
        )
        self.assertIs(Stage.PLAIN_QUAD9, later.stage)

    def test_uplink_failure_does_not_change_configuration(self):
        decision = Sentinel().tick(self.observation(probe=ProbeKind.UPLINK, failures=2))
        self.assertFalse(decision.apply)
        self.assertEqual(2, decision.failures)
        self.assertEqual(300, decision.pause_seconds)

    def test_transition_pause_blocks_flapping(self):
        decision = Sentinel().tick(
            self.observation(stage=Stage.CLOUDFLARE_DOH, failures=2, now=10_100, last_change=9_950)
        )
        self.assertFalse(decision.apply)
        self.assertEqual(150, decision.pause_seconds)

    def test_return_to_google_requires_stable_hour(self):
        early = Sentinel().tick(
            self.observation(stage=Stage.PLAIN_QUAD9, probe=ProbeKind.OK, now=13_599, stable_since=10_000)
        )
        self.assertFalse(early.apply)
        ready = Sentinel().tick(
            self.observation(stage=Stage.PLAIN_QUAD9, probe=ProbeKind.OK, now=13_600, stable_since=10_000)
        )
        self.assertTrue(ready.apply)
        self.assertIs(Stage.GOOGLE_DOH, ready.stage)
        self.assertEqual(3600, ready.retry_delay)

    def test_failed_returns_grow_backoff(self):
        first = Sentinel().tick(
            self.observation(stage=Stage.GOOGLE_DOH, failures=2, retry_delay=3600)
        )
        self.assertEqual(10_800, first.retry_delay)
        second = Sentinel().tick(
            self.observation(stage=Stage.GOOGLE_DOH, failures=2, retry_delay=10_800)
        )
        self.assertEqual(21_600, second.retry_delay)
        third = Sentinel().tick(
            self.observation(stage=Stage.GOOGLE_DOH, failures=2, retry_delay=21_600)
        )
        self.assertEqual(21_600, third.retry_delay)

    def test_recovery_uses_backoff_interval(self):
        decision = Sentinel().tick(
            self.observation(
                stage=Stage.PLAIN_YANDEX,
                probe=ProbeKind.OK,
                now=20_799,
                stable_since=10_000,
                retry_delay=10_800,
            )
        )
        self.assertFalse(decision.apply)

    def test_total_failure_stays_on_yandex(self):
        decision = Sentinel().tick(self.observation(stage=Stage.PLAIN_YANDEX, failures=2))
        self.assertFalse(decision.apply)
        self.assertIs(Stage.PLAIN_YANDEX, decision.stage)
        self.assertEqual(300, decision.pause_seconds)


if __name__ == "__main__":
    unittest.main()
