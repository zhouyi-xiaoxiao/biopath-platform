from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import biopath_build_backend as backend


def _list_after(text: str, start: str) -> list[str]:
    match = re.search(re.escape(start) + r"\s*=\s*\[(.*?)\]", text, re.DOTALL)
    assert match, start
    return re.findall(r'"([^"]+)"', match.group(1))


def test_built_package_declares_the_same_dependencies_as_pyproject():
    text = (ROOT / "pyproject.toml").read_text()
    assert backend.REQUIRES_DIST == _list_after(text, "\ndependencies")
    assert backend.EXTRAS == {"dev": _list_after(text, "\ndev")}

    metadata = backend._metadata()
    assert "Requires-Dist: uvicorn\n" in metadata
    assert 'Requires-Dist: pytest; extra == "dev"\n' in metadata
