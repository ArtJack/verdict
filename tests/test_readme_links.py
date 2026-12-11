"""The README is read off GitHub as well, so a link in it has to work there too.

The plugin directory serves the README from the `directory` branch, which carries no
`tests/`, `eval/` or `.qa/`, and other sites copy the README without the repository
around it. A relative link lands on nothing in both places: on 2026-12-10, 24 of the
README's link targets were missing from the `directory` branch. So every link into this
repository is absolute, on `main`, and names a path that exists here.
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
README = (REPO / "README.md").read_text(encoding="utf-8")
LINK = re.compile(r"\]\(([^)\s]+)\)")
OWN = re.compile(r"https://github\.com/ArtJack/verdict/(blob|tree)/main/([^#?]+)")


def _targets():
    return LINK.findall(README)


def test_the_readme_has_no_relative_link():
    relative = [t for t in _targets()
                if not t.startswith(("https://", "http://", "#", "mailto:"))]
    assert not relative, f"a relative link dies off GitHub: {relative}"


def test_every_link_into_this_repository_names_a_path_that_exists():
    own = [OWN.match(t) for t in _targets()]
    own = [m for m in own if m]
    assert own, "the README links into this repository"
    for m in own:
        kind, path = m.groups()
        target = REPO / path.rstrip("/")
        assert target.exists(), f"{m.group(0)}: no {path} in this repository"
        assert (kind == "tree") == target.is_dir(), (
            f"{m.group(0)}: a folder is a tree link, a file a blob link")
