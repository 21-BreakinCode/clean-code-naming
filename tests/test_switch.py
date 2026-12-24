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


def test_off_removes_the_hook_that_on_wrote(repository):
    repository.switch_on()
    repository.switch("off")
    assert not hook_file(repository).exists()


def test_off_silences_one_repository_until_on(repository, make_repository):
    other = make_repository("other")
    for checkout in (repository, other):
        checkout.write("a.py", "def user_total(): pass\n")
    repository.switch("off")
    assert repository.end_turn() == ""
    assert "user_total" in other.end_turn()

    repository.switch_on()
    assert "user_total" in repository.end_turn()


def test_off_silences_a_linked_worktree(repository):
    repository.write("start.py", "limit = 1\n")
    repository.commit_all()
    linked = repository.folder.parent / "linked"
    repository.run("git", "worktree", "add", "-q", str(linked))
    (linked / "a.py").write_text("def user_total(): pass\n")
    repository.switch("off")
    assert repository.end_turn(folder=linked) == ""
    repository.switch_on()
    assert "user_total" in repository.end_turn(folder=linked)


def test_off_works_beside_a_foreign_hook(repository):
    foreign = b"#!/bin/sh\necho mine\n"
    hook_file(repository).parent.mkdir(exist_ok=True)
    hook_file(repository).write_bytes(foreign)
    repository.write("a.py", "def user_total(): pass\n")
    assert repository.switch("off", check=False).returncode == 0
    assert repository.end_turn() == ""
    assert hook_file(repository).read_bytes() == foreign


def test_off_names_the_line_to_remove_from_a_foreign_hook(repository):
    foreign = b"#!/bin/sh\ncheck-naming check --staged\n"
    hook_file(repository).parent.mkdir(exist_ok=True)
    hook_file(repository).write_bytes(foreign)
    repository.write("a.py", "def user_total(): pass\n")
    refused = repository.switch("off", check=False)
    assert refused.returncode != 0
    assert "check-naming check --staged" in refused.stderr
    assert hook_file(repository).read_bytes() == foreign
    assert repository.end_turn() == ""
