SHELL := /bin/bash
-include config/stack.env
export
.PHONY: check diagrams diagrams-on-device serve mermaid inventory sync-automation secrets
check: diagrams secrets personal
	@python3 -c "import ast,glob;[ast.parse(open(f).read(),f) for f in glob.glob('scripts/**/*.py',recursive=True)];print('python ok')"
	@for f in scripts/**/*.sh scripts/automation/bin/*.sh on-device/scripts/*.sh; do [ -f $$f ] && bash -n $$f; done; echo "shell ok"
diagrams:
	cd architecture && likec4 validate . && likec4 export png -o export .
diagrams-on-device:
	cd on-device/architecture && likec4 validate . && likec4 export png -o export .
mermaid:
	cd architecture && likec4 gen mermaid -o export/mermaid .
serve:
	cd architecture && likec4 serve .
inventory:
	bash scripts/inventory.sh > docs/inventory.local.md   # machine-specific, gitignored
sync-automation:
	rsync -a --exclude __pycache__ "$${DEVAUTO_ROOT:-$$HOME/dev-automation}/bin/" scripts/automation/bin/
	@git --no-pager diff --stat -- scripts/automation || true
	@echo "Review for hard-coded ids/hosts before committing."
secrets:
	gitleaks dir . --no-banner
personal:
	@bash scripts/personal-check.sh
