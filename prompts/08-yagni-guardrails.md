# 08 — YAGNI guardrails

On the dev server, in the automation folder (`$DEVAUTO_ROOT`), with `config/stack.env` loaded:

1. Back up every agent's instructions file (Paperclip: `~/.paperclip/instances/<instance>/companies/<company-id>/agents/<agent-id>/instructions/AGENTS.md`).
2. Copy `scripts/automation/bin/yagni_agents.py` and run it without flags (dry run), then with `--apply`. Verify each AGENTS.md has exactly one `YAGNI:START` block. Edit the text in the script, not in the files, so re-runs stay idempotent. Optionally also install **Ponytail** (`dietrichgebert/ponytail`, see prompt `09-agent-skills.md`) for the 7-rung decision ladder and `/ponytail-review` / `/ponytail-audit` commands.
3. In the PR-review script, make sure `scope()` runs on every analysed PR: net lines, new files and manifest changes, excluding generated/lock/dist/export paths. Flags go in the PR comment and the review issue, and force the CTO as reviewer.
4. In the weekly audit, record 7-day net growth per repo on the integration branch. Alert the owner only above `DEVAUTO_GROWTH_NET_LINES`.
5. Check whether `repowise dead-code` finds anything for each repo's language; if not, propose the language-native tool for CI instead.
6. Test with `--dry-run` or a read-only script against 2–3 open PRs; report the flags each PR got. Enable only after that.
Report briefly: agents updated, PR flags seen in the test, growth numbers per repo.
