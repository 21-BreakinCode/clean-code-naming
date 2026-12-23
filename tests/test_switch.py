def hook_file(repository):
    return repository.folder / ".git/hooks/pre-commit"


def test_on_installs_the_command_and_the_hook(repository):
    repository.switch_on()
    installed = repository.home / ".local/bin/check-naming"
    assert repository.run(str(installed), "check").returncode == 0
    assert (repository.home / "uv-tools/check-naming").is_dir()
    assert "check-naming check --staged" in hook_file(repository).read_text()
    assert repository.switch_on(check=False).returncode == 0


def test_on_keeps_a_foreign_hook(repository):
    foreign = b"#!/bin/sh\necho mine\n"
    hook_file(repository).parent.mkdir(exist_ok=True)
    hook_file(repository).write_bytes(foreign)
    refused = repository.switch_on(check=False)
    assert refused.returncode != 0
    assert "check-naming check --staged" in refused.stderr
    assert hook_file(repository).read_bytes() == foreign


def test_on_refuses_a_hooks_folder_outside_the_repository(repository):
    shared = repository.home / "shared-hooks"
    shared.mkdir()
    repository.run("git", "config", "core.hooksPath", str(shared))
    assert "outside .git" in repository.switch_on(check=False).stderr
    assert list(shared.iterdir()) == []


def test_off_removes_only_its_own_hook(repository):
    repository.switch_on()
    repository.run("check-naming", "off")
    assert not hook_file(repository).exists()

    foreign = b"#!/bin/sh\ncheck-naming check --staged\n"
    hook_file(repository).write_bytes(foreign)
    repository.run("check-naming", "off", check=False)
    assert hook_file(repository).read_bytes() == foreign
