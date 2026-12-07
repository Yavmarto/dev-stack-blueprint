Onboard a new project "<name>" (repo <github-url>, local path <path>) into the stack:
1. Clone to <path>, ensure `dev` branch exists and CI workflow runs on the self-hosted runner.
2. Paperclip: create the project + workspace (cwd, repoUrl); add it to the agent routines if they're project-scoped.
3. Repowise: add the repo to ~/repowise-workspace (`repowise workspace add <path>` or edit the yaml) → update index →
   `repowise hook install --security` in the repo → add the Repowise block to AGENTS.md.
4. LikeC4: create the architecture issue from prompt 04 for this project.
5. devauto: nothing to configure if discovery is runtime-based; run `devauto.py sweep --dry-run` and confirm it sees the repo.
6. Rakazo: optionally spawn a project bot from templates/rakazo-bots/project.md.
Report each step in one line.
