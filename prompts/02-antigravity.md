Set up Google Antigravity CLI as the runtime for Paperclip agents on this Mac.
1. Install `agy` (to ~/.local/bin) and sign in with my Google account (I'll take over for OAuth). Run `agy update`, report
   `agy --version`.
2. Install the Paperclip adapter plugin `@weslleycapelari/adapter-antigravity-local` into ~/.paperclip/adapter-plugins and
   restart Paperclip; switch every agent to adapter `antigravity_local`. Models: CEO high-effort flagship, CTO/Engineer/QA a
   strong coding model, the rest a cheaper medium model (list available models with `agy` and propose).
3. Smoke test: assign a trivial issue ("reply with the repo name") to the Engineer and confirm the run completes.
4. Remote use: `agy remote-control start --name "<Mac name>"`, confirm `agy remote-control status` is active, tell me to open
   antigravity.google.com.


Optional alternatives: Claude Code and Codex CLI (do not switch existing agents without approval).
1. Install Claude Code with `brew install --cask claude-code` and Codex with `brew install --cask codex`; check
   `claude --version` and `codex --version`. See https://code.claude.com/docs/en/setup and
   https://developers.openai.com/codex/cli/ for current prerequisites and alternatives.
2. Have the account owner run `claude` and `codex login` interactively and complete sign-in. Never copy credentials into
   this repo, prompts, issue comments, or logs. Verify access with a minimal interactive session.
3. For an agent explicitly selected for either runtime, configure Paperclip's built-in `claude_local` or `codex_local`
   adapter respectively, using the installed CLI and an authorized account. Keep existing agents unchanged otherwise.
   Check the installed Paperclip version and adapter configuration, then run one bounded test heartbeat and report its result.
   See https://docs.paperclip.ing/guides/org/agent-adapters/ for runner and adapter setup.
4. Register Repowise for each CLI as in prompt 03. Verify it in the actual agent runtime home as well as the interactive
   user home: Paperclip may use a managed home for Codex. Do not copy authentication files to make MCP work.
