Call repowise first for where/how/why questions about this repo's code.
- search_codebase(query) finds an identifier or literal: `lines` are read from live files; `complete: true` means every match.
- get_context(targets=[symbol], include=["references"]) before a rename: a `complete` list is the whole edit set. include=["files"] on a directory lists its files and tests.
- get_answer(question): one how/where/why question per call.
- get_why before changing an established pattern.
Paths in replies are relative to their repo's root: <repo-a>=/path/to/repo-a, <repo-b>=/path/to/repo-b.
In this workspace, use get_architecture for the workspace's coupling and architecture score and get_blast_radius for the services a change reaches in other repos.