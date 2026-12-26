# RouterOS DNS Sentinel

Architecture-aware DNS and DNS-over-HTTPS failover for MikroTik RouterOS, with response-integrity checks, anti-flapping, Yandex fallback and a per-router rollback.

**Status: development.** Host-side tests are available. CHR and physical-router verification has **not run** yet; see [docs/verification.md](docs/verification.md).

[Русская версия](README.ru.md) · [Command reference](docs/commands.md) · [Architecture](docs/architecture.md) · [Install and rollback](docs/install-and-rollback.md)

## Why this project

RouterOS has one active `use-doh-server`. When it is set, ordinary `servers` are not a working automatic fallback. A watchdog must change the configuration explicitly and then verify the result.

A reachable DNS resolver is not necessarily an honest one. Public DNS can be blocked, redirected or answered by another resolver. Sentinel therefore checks both fresh answers and their expected content instead of relying on ping.

## Fallback chain

```text
Google DoH
  → Cloudflare DoH
  → plain DNS 1.1.1.1
  → plain DNS 9.9.9.9
  → Yandex Basic 77.88.8.8,77.88.8.1
```

Three failed probe series move to the next stage. A transition pause is 5 minutes. Recovery to Google starts after 60 minutes of stable operation; repeated failures increase the retry delay from 1 to 3 to 6 hours.

## Architecture profiles

| `architecture-name` | DoH policy |
|---|---|
| `arm` | Only Google and Cloudflare DoH verified with HTTP/1.1; Quad9 DoH is rejected. Plain Quad9 and Yandex are available. |
| `arm64` | HTTP/2 endpoints are allowed only after an exact-version test with RouterOS 7.23 or newer. |
| `x86` | Same HTTP/2 rule for x86 and CHR. |

Unknown architectures, unsupported versions, unsynchronized NTP, disabled scheduler/fetch or conflicting watchdogs stop installation.

## Health checks

Each probe uses a randomized name to avoid trusting cached answers:

- `*.8.8.8.8.nip.io` must return `8.8.8.8`;
- a second independent `sslip.io` query must return its embedded address;
- a randomized nonexistent name must return NXDOMAIN.

Timeouts, TLS/CA errors, substituted answers and uplink failures are logged separately. FWD/static records are not used as global canaries and are not rewritten automatically. Certificate verification remains enabled and the weekly Mozilla CA update is preserved.

## Quick start

1. Check the router without changing it:

   ```routeros
   /system resource print
   /system device-mode print
   /system ntp client print
   /ip dns print
   /system scheduler print detail show-ids
   ```

   These commands show the RouterOS version and architecture, scheduler/fetch capability, time synchronization, active DNS and possible watchdog conflicts. Copy the current values into a local, ignored `routeros/config.local.rsc` before making any changes.

2. Follow [docs/install-and-rollback.md](docs/install-and-rollback.md): copy `routeros/config.example.rsc`, fill in the original values, upload the RouterOS files and run preflight before install.
3. Inspect fresh answers and `/log print where message~"dns-sentinel"` after every transition.
4. Keep `routeros/rollback.rsc` and the original local configuration available. A failed apply or rollback requires a read-only inspection before another attempt.

[Full command explanations](docs/commands.md) describe what each command does and why it is needed.

## Repository layout

- `routeros/` — watchdog, preflight, install, rollback and CA update;
- `profiles/` — HTTP capability profiles;
- `tools/` — Python reference model and public-data scanner;
- `tests/` — unit and RouterOS contract tests;
- `docs/` — architecture, providers, operations and verification;
- `.github/workflows/` — host-side checks without router credentials.

## Security and privacy

Public resolver addresses are not secrets. Real identities, addresses, exports, serial numbers, VPN configuration, credentials and DNS logs are excluded from this repository. Examples use `router-a`, `router-b` and RFC 5737 addresses. See [docs/security-and-privacy.md](docs/security-and-privacy.md) and [SECURITY.md](SECURITY.md).

## License

MIT; see [LICENSE](LICENSE).
