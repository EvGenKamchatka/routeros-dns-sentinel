# CHR smoke protocol

## Status

**BLOCKED** — no isolated CHR x86 7.24.6 image, GNS3 project, VirtualBox, VMware or QEMU executable was found in the current environment. Production routers were not used as a substitute. No RouterOS apply was performed by this protocol.

## Required procedure when CHR is available

1. Create an isolated CHR x86 7.24.6 and record only generic test metadata.
2. Upload config/preflight/install/watchdog/rollback and run `/import file-name=install.rsc verbose=yes dry-run`. Require no syntax errors and no configuration changes.
3. Fill a generic `config.local.rsc`, apply install and verify one new scheduler and the expected bootstrap records.
4. For each stage require a fresh correct NOERROR and NXDOMAIN.
5. Simulate failure of every endpoint and require exactly three failures before each transition.
6. Substitute a canary answer; require `SUBSTITUTED` and Cloudflare plain suppression for 6 hours.
7. Remove IP connectivity; require `UPLINK` and no configuration change.
8. Verify the 5-minute transition pause, 60-minute recovery and 1/3/6-hour backoff without flapping.
9. Interrupt apply after a partial write; require a read-only inspection before any retry.
10. Run rollback and compare original DNS, previous watchdog disabled state, static/FWD and CA update presence.

Record only `PASS` or a concrete failure with generic values. Do not include router exports, DNS logs or real addresses.
