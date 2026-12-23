import os
import subprocess
import sys
from pathlib import Path

import pytest

class TemporaryRepository:
    def __init__(self, folder: Path, home: Path):
        self.folder = folder
        self.home = home
        virtual_environment = str(Path(sys.executable).parent)
        real_path = os.pathsep.join(
            entry for entry in os.environ["PATH"].split(os.pathsep) if entry != virtual_environment
        )
        self.environment = {
            **{key: text for key, text in os.environ.items() if not key.startswith("GIT_")},
            "HOME": str(home),
            "PATH": f"{home}/.local/bin{os.pathsep}{real_path}",
            "UV_TOOL_DIR": str(home / "uv-tools"),
            "UV_TOOL_BIN_DIR": str(home / ".local/bin"),
            "UV_CACHE_DIR": subprocess.check_output(["uv", "cache", "dir"], text=True).strip(),
            "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.run("git", "init", "-q", "-b", "main")
        self.run("git", "config", "user.name", "Test")
        self.run("git", "config", "user.email", "test@example.com")

    def run(self, *command, stdin=None, check=True):
        return subprocess.run(
            command, cwd=self.folder, env=self.environment, input=stdin,
            capture_output=True, text=True, check=check,
        )

    def write(self, path: str, text: str):
        target = self.folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit_all(self, message="change"):
        self.run("git", "add", "-A")
        self.run("git", "commit", "-q", "--no-verify", "-m", message)

    def head(self):
        return self.run("git", "rev-parse", "HEAD").stdout.strip()

    def switch_on(self, check=True):
        return self.run(str(Path(sys.executable).parent / "check-naming"), "on", check=check)


@pytest.fixture
def repository(tmp_path):
    folder, home = tmp_path / "repository", tmp_path / "home"
    folder.mkdir()
    home.mkdir()
    return TemporaryRepository(folder, home)
