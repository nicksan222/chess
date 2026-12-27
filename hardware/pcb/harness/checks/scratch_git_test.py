"""Tests must never write to the repository of the person who runs them."""

import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from .scratch_git import folder_outside_git, git


def commits(repository: Path) -> int:
    count = subprocess.run(
        ("git", "rev-list", "--all", "--count"),
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    )
    return int(count.stdout)


class ScratchGitTest(unittest.TestCase):
    def test_a_commit_hook_does_not_lead_a_test_to_its_own_repository(self) -> None:
        """Git tells a hook its repository in GIT_DIR, which wins over the folder."""
        with folder_outside_git() as outer:
            git(outer, "init", "--quiet")
            hook = {"GIT_DIR": str(outer / ".git")}
            with patch.dict(os.environ, hook), folder_outside_git() as scratch:
                git(scratch, "init", "--quiet")
                git(scratch, "commit", "--quiet", "--allow-empty", "--message", "one")
                self.assertEqual(commits(scratch), 1)
            self.assertEqual(commits(outer), 0)


if __name__ == "__main__":
    unittest.main()
