"""nox build configuration for Documenteer."""

import os
import shutil
from pathlib import Path

import nox
from nox_uv import session

# The canonical Python version for development, declared in .python-version
# so uv (``uv run``, ``uv sync``) and CI pick up the same interpreter. nox
# itself runs on that interpreter when invoked through ``uv run``, so the
# sessions without an explicit ``python`` (lint, docs, ...) inherit it too.
_DEFAULT_PYTHON = (
    Path(__file__).parent.joinpath(".python-version").read_text().strip()
)

# Every Python version the project supports; the test/typing/demo sessions
# are parametrized over this list. Keep it in sync with the classifiers in
# pyproject.toml and the matrix in the GitHub Actions workflows.
_PYTHONS = ["3.12", "3.13", "3.14", "3.15"]

# Default sessions (run when nox is invoked without -s) stay lean: lint, the
# Sphinx 8/9 test runs on the canonical Python, Sphinx 8 typing, and a docs
# build. The full Python x Sphinx grid (including the Sphinx "dev" runs) is
# opt-in via ``nox -s test`` / ``nox -s typing``.
nox.options.sessions = [
    "lint",
    f"typing-{_DEFAULT_PYTHON}(sphinx='8')",
    f"test-{_DEFAULT_PYTHON}(sphinx='8')",
    f"test-{_DEFAULT_PYTHON}(sphinx='9')",
    "docs",
]

# Other nox defaults
nox.options.default_venv_backend = "uv"
nox.options.reuse_existing_virtualenvs = True

# Extras carrying the Sphinx themes and extensions for guides and technotes.
# These cover everything needed to test, type-check, and build the docs.
_EXTRAS = ["guide", "technote"]

# The three demo technote projects built by the ``demo`` session.
_DEMOS = ["rst-technote", "md-technote", "ipynb-technote"]

# Map each Sphinx parametrize ID to the pip requirement that overrides the
# Sphinx version resolved from uv.lock in the session environment.
_SPHINX_SPECS = {
    "8": "sphinx==8.*",
    "9": "sphinx==9.*",
    "dev": "git+https://github.com/sphinx-doc/sphinx.git#egg=sphinx",
}


# Sphinx extensions whose releases are tied to specific Sphinx versions. They
# are re-resolved together with the Sphinx override so that each session gets
# a release that supports its Sphinx, as a user installing that Sphinx would.
# Otherwise the release in uv.lock, which is resolved for the newest Sphinx,
# is left in place and can import Sphinx internals that an older Sphinx lacks.
_SPHINX_COUPLED_EXTENSIONS = ["sphinx-autodoc-typehints"]

# The oldest Python that the Sphinx development branch supports. Sphinx drops
# Python versions on its main branch before Documenteer does, so the "dev"
# sessions are skipped on the Pythons that can no longer install it. Keep
# this in sync with ``requires-python`` in Sphinx's pyproject.toml and with
# the matrix ``exclude`` in .github/workflows/ci-cron.yaml.
_SPHINX_DEV_MIN_PYTHON = (3, 13)


def _override_sphinx(session: nox.Session, sphinx: str) -> None:
    """Install a specific Sphinx version over the resolved environment.

    nox_uv installs the project with the locked Sphinx; this then pins the
    parametrized Sphinx version on top via ``uv pip install``, reproducing the
    per-factor ``deps`` of the old tox test/typing environments. The
    extensions in ``_SPHINX_COUPLED_EXTENSIONS`` are resolved in the same
    install so that they match that Sphinx version.

    The session is skipped when the Sphinx development branch no longer
    supports the session's Python, because that combination cannot be
    installed at all.
    """
    if sphinx == "dev":
        python = tuple(int(part) for part in str(session.python).split("."))
        if python < _SPHINX_DEV_MIN_PYTHON:
            minimum = ".".join(str(part) for part in _SPHINX_DEV_MIN_PYTHON)
            session.skip(
                f"The Sphinx development branch requires Python {minimum} "
                f"or later; not available on Python {session.python}"
            )
    session.install(_SPHINX_SPECS[sphinx], *_SPHINX_COUPLED_EXTENSIONS)


@session(uv_only_groups=["lint"], uv_no_install_project=True)
def lint(session: nox.Session) -> None:
    """Run the prek hooks (incl. the prettier web-asset hook)."""
    session.run("prek", "run", "--all-files", *session.posargs)


@session(python=_PYTHONS, uv_groups=["test"], uv_extras=_EXTRAS)
@nox.parametrize("sphinx", ["8", "9", "dev"])
def test(session: nox.Session, sphinx: str) -> None:
    """Run the test suite with pytest.

    Coverage is opt-in: set the ``DOCUMENTEER_COVERAGE`` environment variable
    to run under coverage and emit a combined report after the test sessions.
    In CI, where each matrix cell uploads its raw ``.coverage.*`` for a central
    combine job, also set ``DOCUMENTEER_COVERAGE_NO_COMBINE`` to skip the
    per-invocation combine and preserve the un-combined data files.
    """
    _override_sphinx(session, sphinx)
    if os.environ.get("DOCUMENTEER_COVERAGE"):
        session.run("coverage", "run", "-m", "pytest", *session.posargs)
        if not os.environ.get("DOCUMENTEER_COVERAGE_NO_COMBINE"):
            session.notify("coverage-report")
    else:
        session.run("pytest", *session.posargs)


@session(python=_PYTHONS, uv_groups=["typing"], uv_extras=_EXTRAS)
@nox.parametrize("sphinx", ["8", "9", "dev"])
def typing(session: nox.Session, sphinx: str) -> None:
    """Check type annotations with mypy."""
    _override_sphinx(session, sphinx)
    session.run("mypy", "src", "tests", *session.posargs)


@session(
    name="coverage-report", uv_only_groups=["test"], uv_no_install_project=True
)
def coverage_report(session: nox.Session) -> None:
    """Combine and report coverage from the test sessions.

    Triggered automatically after the ``test`` sessions when
    ``DOCUMENTEER_COVERAGE`` is set; may also be run directly to re-display the
    most recent combined report.
    """
    if list(Path.cwd().glob(".coverage.*")):
        session.run("coverage", "combine")
    session.run("coverage", "report")


@session(uv_groups=["docs"], uv_extras=_EXTRAS)
def docs(session: nox.Session) -> None:
    """Build the Sphinx documentation."""
    if Path("docs/_build").exists():
        shutil.rmtree("docs/_build")
    if Path("docs/dev/api/contents").exists():
        shutil.rmtree("docs/dev/api/contents")
    session.run("make", "-C", "docs", "html", external=True)


@session(name="docs-linkcheck", uv_groups=["docs"], uv_extras=_EXTRAS)
def docs_linkcheck(session: nox.Session) -> None:
    """Check links in the Sphinx documentation."""
    session.run("make", "-C", "docs", "linkcheck", external=True)


@session(uv_only_groups=["vale"], uv_no_install_project=True)
def vale(session: nox.Session) -> None:
    """Lint documentation prose with Vale (advisory; never blocks).

    ``vale sync`` downloads the Google package into styles/ (gitignored).
    Pass paths as posargs to lint a subset, e.g.
    ``nox -s vale -- docs/guides/citations/index.rst``; the default is
    ``docs``.
    A nonzero Vale exit only means it had findings, so it is tolerated.
    This session is deliberately not in ``nox.options.sessions``.
    """
    session.run("vale", "sync")
    session.run(
        "vale",
        # Only lint sources; skips docs/_build HTML and .rst.txt copies.
        "--glob=*.{rst,md}",
        *(session.posargs or ["docs"]),
        success_codes=[0, 1],
    )


@session(python=_PYTHONS, uv_groups=["test"], uv_extras=_EXTRAS)
@nox.parametrize("sphinx", ["8", "9", "dev"])
def demo(session: nox.Session, sphinx: str) -> None:
    """Build the demo technote projects as an end-to-end smoke test.

    Parametrized over Python and Sphinx like ``test``/``typing`` so the demo
    build is exercised across the full matrix in CI.
    """
    _override_sphinx(session, sphinx)
    for demo_name in _DEMOS:
        build_dir = Path("demo") / demo_name / "_build"
        if build_dir.exists():
            shutil.rmtree(build_dir)
        doctree_dir = (session.cache_dir / "doctrees" / demo_name).absolute()
        session.run(
            "sphinx-build",
            "--keep-going",
            "-n",
            "-W",
            "-T",
            "-b",
            "html",
            "-d",
            str(doctree_dir),
            f"demo/{demo_name}",
            f"demo/{demo_name}/_build/html",
        )


@session(
    name="packaging", uv_only_groups=["packaging"], uv_no_install_project=True
)
def packaging(session: nox.Session) -> None:
    """Build the PyPI package and check it.

    The build and the checks are the ones that the ``test-package`` job in
    GitHub Actions runs for a release. The build accepts only the build
    tools that uv.lock pins through the ``build`` dependency group.
    """
    if Path("dist").exists():
        shutil.rmtree("dist")
    constraints = Path(session.create_tmp()) / "build-constraints.txt"
    session.run(
        "uv",
        "export",
        "--locked",
        "--only-group=build",
        "--format=requirements-txt",
        f"--output-file={constraints}",
        external=True,
        silent=True,
    )
    session.run(
        "uv",
        "build",
        "--no-sources",
        "--require-hashes",
        f"--build-constraints={constraints}",
        external=True,
    )
    wheels = [str(p) for p in Path("dist").glob("*.whl")]
    sdists = [str(p) for p in Path("dist").glob("*.tar.gz")]
    session.run("check-wheel-contents", *wheels)
    session.run("twine", "check", "--strict", *wheels, *sdists)


@nox.session(name="scriv-create")
def scriv_create(session: nox.Session) -> None:
    """Create a changelog fragment."""
    session.install("scriv")
    session.run("scriv", "create")


@nox.session(name="scriv-collect")
def scriv_collect(session: nox.Session) -> None:
    """Collect changelog fragments into the changelog."""
    session.install("scriv")
    session.run("scriv", "collect", "--add", "--version", *session.posargs)
