import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).parents[1]
HOOKS = json.loads((PLUGIN_ROOT / "hooks/hooks.json").read_text())["hooks"]


class TemporaryRepository:
    def __init__(self, folder: Path, home: Path):
        self.folder = folder
        self.home = home
        virtual_environment = str(Path(sys.executable).parent)
        real_path = os.pathsep.join(
            entry for entry in os.environ["PATH"].split(os.pathsep) if entry != virtual_environment
        )
        self.environment = {
            **{key: text for key, text in os.environ.items() if not key.startswith(("GIT_", "VIRTUAL_ENV"))},
            "HOME": str(home),
            "PATH": f"{home}/.local/bin{os.pathsep}{real_path}",
            "UV_TOOL_DIR": str(home / "uv-tools"),
            "UV_TOOL_BIN_DIR": str(home / ".local/bin"),
            "UV_CACHE_DIR": subprocess.check_output(["uv", "cache", "dir"], text=True).strip(),
            "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT),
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

    def switch(self, action, check=True):
        return self.run(str(Path(sys.executable).parent / "check-naming"), action, check=check)

    def switch_on(self, check=True):
        return self.switch("on", check=check)

    def run_hook(self, event_name, check=True, folder=None, **event):
        command = HOOKS[event_name][0]["hooks"][0]["command"]
        event = {"hook_event_name": event_name, "cwd": str(folder or self.folder), **event}
        return self.run("sh", "-c", command, stdin=json.dumps(event), check=check)

    def end_turn(self, **options):
        return self.run_hook("Stop", **{"stop_hook_active": False, **options}).stdout

    def remove_uv_from_path(self):
        self.environment["PATH"] = "/usr/bin:/bin"


@pytest.fixture
def make_repository(tmp_path):
    home = tmp_path / "home"
    home.mkdir()

    def make(name):
        folder = tmp_path / name
        folder.mkdir()
        return TemporaryRepository(folder, home)

    return make


@pytest.fixture
def repository(make_repository):
    return make_repository("repository")
