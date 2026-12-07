Install LikeC4 on this Mac (`npm i -g likec4`, report version). Then for project "<project>" create one Paperclip issue for the
CTO with this description:

"Build a LikeC4 architecture model in `architecture/` on a new branch/worktree off origin/dev (don't touch uncommitted work):
spec.c4, model.c4 (actors, systems, containers, components from the real code — use repowise first), deployment.c4,
views.c4 with C4 L1 context, L2 containers, L3 components per backend container, a deployment view, dynamic views for the
main user journeys/data flows, and a domain ontology (views + `ontology.ttl`). Generate: static site (`likec4 build`), PNGs
(`likec4 export png`), Mermaid/PlantUML/D2/JSON (`likec4 gen …`). Add a `make arch` target and architecture/README.md with a
component → code-path map. `likec4 validate` must pass. Open a PR to dev; comment PR link, view list, validate result and
attach the L1, L2 and ontology PNGs; mark done or blocked with the reason."

Then set a quiet watch on the issue state and report when done.
