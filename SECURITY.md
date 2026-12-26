# Security policy

## Reporting

Contact the repository owner through their GitHub profile. Do not open a public issue with credentials, private topology, DNS logs or an unredacted router export.

Include the affected file and version, a minimal reproduction with generic addresses, the expected result and the actual result. Do not run a proof of concept against someone else's router.

## Scope

This repository contains RouterOS scripts, a Python reference model and a public-data scanner. Reports about unsafe DNS transitions, rollback to a partial state, disabled certificate verification and accidental publication of sensitive data are welcome.

Public resolver addresses and generic examples are intentional. Do not report them as leaked credentials.

## Verification

Host-side checks run without router credentials. CHR and physical verification are marked `NOT RUN` until actually performed. A green host suite alone does not prove RouterOS compatibility.
