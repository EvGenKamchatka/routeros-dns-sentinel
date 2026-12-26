import re
from dataclasses import dataclass
from enum import Enum, IntEnum


class Stage(IntEnum):
    GOOGLE_DOH = 0
    CLOUDFLARE_DOH = 1
    PLAIN_CLOUDFLARE = 2
    PLAIN_QUAD9 = 3
    PLAIN_YANDEX = 4


class ProbeKind(Enum):
    OK = "ok"
    TIMEOUT = "timeout"
    TLS = "tls"
    SUBSTITUTED = "substituted"
    UPLINK = "uplink"


class StateConfig(tuple):
    def __new__(cls, use_doh_server, servers):
        return tuple.__new__(cls, (use_doh_server, servers))

    @property
    def use_doh_server(self):
        return self[0]

    @property
    def servers(self):
        return self[1]


STATE_CONFIGS = {
    Stage.GOOGLE_DOH: StateConfig("https://dns.google/dns-query", None),
    Stage.CLOUDFLARE_DOH: StateConfig("https://cloudflare-dns.com/dns-query", None),
    Stage.PLAIN_CLOUDFLARE: StateConfig("", "1.1.1.1"),
    Stage.PLAIN_QUAD9: StateConfig("", "9.9.9.9"),
    Stage.PLAIN_YANDEX: StateConfig("", "77.88.8.8,77.88.8.1"),
}


@dataclass(frozen=True)
class Observation:
    stage: Stage
    probe: ProbeKind
    now: int
    failures: int = 0
    last_change: int = 0
    stable_since: int = 0
    retry_delay: int = 0
    cloudflare_plain_blocked_until: int = 0


@dataclass(frozen=True)
class Decision:
    stage: Stage
    apply: bool
    pause_seconds: int
    reason: str
    failures: int
    retry_delay: int
    cloudflare_plain_blocked_until: int


@dataclass(frozen=True)
class Capability:
    allowed: bool
    http2: bool


def infer_stage(use_doh_server, servers):
    if use_doh_server == STATE_CONFIGS[Stage.GOOGLE_DOH].use_doh_server:
        return Stage.GOOGLE_DOH
    if use_doh_server == STATE_CONFIGS[Stage.CLOUDFLARE_DOH].use_doh_server:
        return Stage.CLOUDFLARE_DOH
    for stage in (Stage.PLAIN_CLOUDFLARE, Stage.PLAIN_QUAD9, Stage.PLAIN_YANDEX):
        if use_doh_server == "" and servers == STATE_CONFIGS[stage].servers:
            return stage
    return None


def capabilities(architecture, version):
    if architecture not in {"arm", "arm64", "x86"}:
        return Capability(allowed=False, http2=False)
    match = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?", version)
    if not match:
        return Capability(allowed=False, http2=False)
    parts = tuple(int(part or 0) for part in match.groups())
    http2 = architecture in {"arm64", "x86"} and parts >= (7, 23, 0)
    if architecture == "arm":
        return Capability(allowed=True, http2=False)
    return Capability(allowed=http2, http2=http2)


class Sentinel:
    def tick(self, observation):
        if observation.probe is ProbeKind.UPLINK:
            return self.decision(observation, observation.stage, False, 300, "uplink")

        remaining_pause = max(0, 300 - (observation.now - observation.last_change))
        if remaining_pause:
            return self.decision(observation, observation.stage, False, remaining_pause, "transition-pause")

        if observation.probe is ProbeKind.OK:
            recovery_after = observation.retry_delay or 3600
            if (
                observation.stage is not Stage.GOOGLE_DOH
                and observation.now - observation.stable_since >= recovery_after
            ):
                return self.decision(
                    observation,
                    Stage.GOOGLE_DOH,
                    True,
                    300,
                    "return-google",
                    failures=0,
                    retry_delay=recovery_after,
                )
            retry_delay = 0 if observation.stage is Stage.GOOGLE_DOH else observation.retry_delay
            return self.decision(
                observation,
                observation.stage,
                False,
                60,
                "healthy",
                failures=0,
                retry_delay=retry_delay,
            )

        failures = observation.failures + 1
        blocked_until = observation.cloudflare_plain_blocked_until
        if observation.probe is ProbeKind.SUBSTITUTED and observation.stage is Stage.PLAIN_CLOUDFLARE:
            blocked_until = max(blocked_until, observation.now + 21_600)
        if failures < 3:
            return self.decision(
                observation,
                observation.stage,
                False,
                60,
                "probe-failure",
                failures=failures,
                cloudflare_plain_blocked_until=blocked_until,
            )
        if observation.stage is Stage.PLAIN_YANDEX:
            return self.decision(
                observation,
                observation.stage,
                False,
                300,
                "all-failed",
                failures=3,
                cloudflare_plain_blocked_until=blocked_until,
            )

        next_stage = Stage(observation.stage + 1)
        if next_stage is Stage.PLAIN_CLOUDFLARE and observation.now < blocked_until:
            next_stage = Stage.PLAIN_QUAD9
        retry_delay = observation.retry_delay
        if observation.stage is Stage.GOOGLE_DOH and retry_delay:
            retry_delay = min(retry_delay * 3, 21_600)
        return self.decision(
            observation,
            next_stage,
            True,
            300,
            "fallback",
            failures=0,
            retry_delay=retry_delay,
            cloudflare_plain_blocked_until=blocked_until,
        )

    @staticmethod
    def decision(
        observation,
        stage,
        apply,
        pause_seconds,
        reason,
        failures=None,
        retry_delay=None,
        cloudflare_plain_blocked_until=None,
    ):
        return Decision(
            stage=stage,
            apply=apply,
            pause_seconds=pause_seconds,
            reason=reason,
            failures=observation.failures if failures is None else failures,
            retry_delay=observation.retry_delay if retry_delay is None else retry_delay,
            cloudflare_plain_blocked_until=(
                observation.cloudflare_plain_blocked_until
                if cloudflare_plain_blocked_until is None
                else cloudflare_plain_blocked_until
            ),
        )
