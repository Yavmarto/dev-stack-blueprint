Deploy the zero-token automation from this blueprint (`scripts/automation`) to `$DEVAUTO_ROOT` (default ~/dev-automation).
1. Copy `scripts/automation/bin`, create `state/ logs/ secrets/ launchd/ config/`; copy `config/stack.env` into
   `$DEVAUTO_ROOT/config/`. Review `devauto.py` for project-specific bits (portfolio paths, build scripts, external volumes,
   Box delivery) and adapt them to my repos — projects must be discovered from the Paperclip API at runtime.
2. Create one launchd plist per job (template `templates/launchd/example-devauto-job.plist`) with the schedule in
   `scripts/automation/README.md`, adjusted to my timezone; install with `bin/install_launchd.sh`.
3. `bin/setup_routines.py --dry-run` then for real: creates the Paperclip routines + webhook secrets (`secrets/webhooks.json`, 0600).
4. Rakazo alerts: in my Status bot create an inbound webhook routine, then run `bin/set_rakazo_alert.sh` (and
   `set_rakazo_digest.sh`) and confirm the test alert arrived.
5. Run every job with `--dry-run` and show a one-line result per job; then enable.
Rules: deterministic work stays in scripts/CI; agents are woken only with compact JSON findings, deduped with cooldowns.
