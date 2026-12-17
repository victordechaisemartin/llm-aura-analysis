import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

IGNORED_PATHS = [
    ".env",
    "data/raw/x",
    "data/labels/x",
    "gold/sheet.xlsx",
]


@pytest.mark.parametrize("path", IGNORED_PATHS)
def test_path_is_gitignored(path: str) -> None:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", path],
        cwd=REPO_ROOT,
        check=False,
    )
    assert result.returncode == 0, f"{path} is not covered by .gitignore"
