Update the dev-stack blueprint repo at ~/dev-stack-blueprint from the live machine:
`make sync-automation`, replace any hard-coded ids/hosts/paths with config values, `make inventory`, update
architecture/*.c4 + docs for anything that changed (new bots, jobs, agents, tools, ports), update prompts if setup steps
changed, `make check`, commit with a clear message. Show me the diff summary; push only if I say so.
