# Contributing

1. Read [AGENTS.md](AGENTS.md) and [docs/security-and-privacy.md](docs/security-and-privacy.md).
2. Keep examples generic: `router-a`, `router-b` and RFC 5737 addresses only. Do not add real identities, exports, VPN configuration, credentials or DNS logs.
3. Write a failing test before implementation and watch it fail for the expected reason. Use Python stdlib for host tooling.
4. Run:

   ```bash
   python -m unittest discover -s tests -v
   python tools/check_public.py .
   git diff --check
   ```

5. Update [docs/verification.md](docs/verification.md) only with checks actually performed. Do not claim CHR or hardware compatibility without a run.
6. Keep RouterOS changes small and provide preflight and rollback for every new transition. Never disable certificate verification or flush the DNS cache for a probe.
7. Commit messages are in Russian, with the reason in the body and a session trailer for agent commits. Use explicit paths for `git add` and `git commit -- <paths>`.

Open an issue for design changes before adding VPN fallback, Yandex DoH, fleet monitoring or automatic router updates.
