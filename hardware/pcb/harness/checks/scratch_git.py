"""Git for tests that need a repository of their own."""

import os
import subprocess
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch


@contextmanager
def folder_outside_git() -> Generator[Path]:
    """An empty folder, and an environment that names no other repository.

    Git tells its hooks in GIT_DIR and GIT_INDEX_FILE which repository they serve, and
    both win over the current folder. The commit hook runs these tests: without this
    they would commit to the branch of the person who is committing.
    """
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("GIT_")
    }
    with (
        tempfile.TemporaryDirectory() as folder,
        patch.dict(os.environ, environment, clear=True),
    ):
        yield Path(folder)


def git(repository: Path, *arguments: str) -> None:
    """Run Git there as somebody, because a build machine has no name of its own."""
    identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
    subprocess.run(("git", *identity, *arguments), cwd=repository, check=True)
