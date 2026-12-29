.PHONY: help
help:
	@echo "Make command reference"
	@echo "  make init ........ (initialize for development)"
	@echo "  make clean ....... (clean up build artifacts)"
	@echo "  make update-deps . (update dependencies and prek hooks)"

.PHONY: init
init:
	uv sync --extra technote --extra guide --group dev --group nox --group lint
	uv run prek install

.PHONY: clean
clean:
	rm -rf .nox
	rm -rf docs/_build
	rm -rf docs/dev/api/contents/*.rst
	make -C demo/rst-technote clean

# Packages that we publish ourselves. "make update-deps" takes a new release
# of these right away, without the seven-day wait.
UV_COOLDOWN_EXEMPT = technote

# Updates every package in uv.lock and every prek hook to the newest release
# that is at least seven days old. This is the same wait as the Dependabot
# cooldown in .github/dependabot.yml.
#
# The first "uv lock" records the seven-day cutoff in uv.lock. With that
# record, "uv lock --check", "uv sync --locked" and "uv export --locked" fail
# unless they get the same cutoff. The second "uv lock" removes the record
# and keeps the versions.
#
# A package in uv.lock that is not in UV_COOLDOWN_EXEMPT, and whose locked
# release is less than seven days old, moves back to an older release. To
# take a newer release of one package, run "uv lock --upgrade-package <name>"
# after this target.
#
# "--freeze" keeps each prek hook pinned to a commit in
# .pre-commit-config.yaml. Without it, "prek autoupdate" replaces the commits
# with tags.
.PHONY: update-deps
update-deps:
	uv lock --upgrade --exclude-newer "7 days" \
	    $(foreach pkg,$(UV_COOLDOWN_EXEMPT),--exclude-newer-package $(pkg)=false)
	uv lock
	uv run --only-group=lint prek autoupdate --freeze --cooldown-days 7
