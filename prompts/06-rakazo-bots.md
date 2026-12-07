Set up my Rakazo bots for this stack (use the templates in templates/rakazo-bots/ and fill placeholders from config/stack.env).
1. Chief: apply `chief.md` as its instructions (fill ids from `paperclipai company list` / `agent list` on the Mac).
   Pin the user-computer connector to my dev Mac's computer id. Chief reaches Paperclip only through the `paperclipai`
   CLI on the Mac (already authed via `paperclipai connect`); verify with `paperclipai issue list -C <id> --json`.
2. Status bot: apply `status.md` and create its routine (cron `0 9,18 * * *`, owner timezone) posting the standard status report; it owns `$DEVAUTO_ROOT` and receives the alert/digest webhooks.
3. One project bot per project from `project.md`.
4. Save shared memory: "all bots very concise and structured; Paperclip only via the paperclipai CLI on the Mac".
Verify each bot answers "status" correctly. Never paste secrets in chat.
