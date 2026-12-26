# Agent rules

## Project

RouterOS DNS Sentinel is a public, architecture-aware DNS and DoH failover project. Public examples must stay generic and must not contain real network information.

## Data allowed in the repository

- Public resolver addresses and public documentation sources.
- `router-a`, `router-b` and documentation-only addresses from RFC 5737: `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`.

Do not commit real router identities, addresses, topology, exports, serial numbers, VPN configuration, DNS logs, credentials, tokens, keys, passwords or local profiles. `routeros/config.local.rsc`, `profiles/local*.rsc`, snapshots and logs are local-only.

## Changes and verification

- Write tests before implementation and watch them fail before making them pass.
- Use Python stdlib only for host-side tooling.
- Run `python -m unittest discover -s tests -v`, `python tools/check_public.py .` and `git diff --check` before publication.
- Do not run RouterOS changes on production routers without the owner's explicit approval of the exact commands and rollback.
- Do not publish claims of unperformed CHR or hardware verification.

## Git

- Commit messages are in Russian: the subject says what changed and the body says why.
- One commit is one logical unit. Use explicit paths for `git add` and `git commit -- <paths>`.
- Do not use destructive commands or force-push without the owner's explicit permission.
- Set identity locally, never with `--global`.
- Before the first commit in a session, determine the session number with `git log --since="<date>" --grep="^Session: <device>-"`.

| Who | user.name | user.email |
|---|---|---|
| Owner | EvGenKamchatka | EvGenKamchatka@users.noreply.github.com |
| AI, home PC | Kimi Code (дом) | kimi-code+home@users.noreply.github.com |
| AI, work PC | Kimi Code (работа) | kimi-code+work@users.noreply.github.com |
| AI, laptop | Kimi Ноутбук | it@4124.ru |

Add a session trailer to agent commits: `Session: <device>-<YYYY-MM-DD>-<NN>`.
