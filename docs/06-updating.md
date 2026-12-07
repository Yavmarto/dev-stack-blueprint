# 6. Updating this blueprint

1. Change the live setup.
2. `make sync-automation` if devauto changed; review diff for machine-specific values (ids, hosts, paths) and move them to
   `config/stack.env`.
3. Update `architecture/*.c4` if a component/relationship changed → `make diagrams`.
4. Update the matching `docs/` page and, if the setup steps changed, the prompt in `prompts/`.
5. `make inventory && make check` (`make personal` must pass), commit, push.

Tip: ask your Rakazo bot "update the dev-stack blueprint" — prompt `prompts/90-update-blueprint.md` does the above.
