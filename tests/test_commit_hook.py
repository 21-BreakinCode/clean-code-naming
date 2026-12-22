import shutil


def commit(repository):
    repository.run("git", "add", "-A")
    return repository.run("git", "commit", "-m", "change", check=False)


def test_commit_stops_until_the_name_is_renamed_or_allowed(repository):
    repository.write("start.py", "limit = 1\n")
    repository.commit_all()
    repository.switch_on()
    first_head = repository.head()

    repository.write("a.py", "\ndef user_total(): pass\n")
    stopped = commit(repository)
    assert stopped.returncode != 0
    assert "a.py:2 user_total" in stopped.stderr
    assert repository.head() == first_head

    repository.write("a.py", "\ndef count_users(): pass\n")
    assert commit(repository).returncode == 0
    second_head = repository.head()
    assert second_head != first_head

    repository.write("b.py", "def user_total(): pass\n")
    assert commit(repository).returncode != 0
    repository.write(".check-naming-allow", "user_total\n")
    assert commit(repository).returncode == 0
    assert repository.head() != second_head


def test_commit_passes_with_one_line_when_the_command_is_missing(repository):
    repository.switch_on()
    shutil.rmtree(repository.home / ".local/bin")
    repository.write("a.py", "def user_total(): pass\n")
    repository.run("git", "add", "-A")
    passed = repository.run("git", "commit", "-q", "-m", "change")
    assert len(passed.stderr.splitlines()) == 1
    assert "not installed" in passed.stderr


def test_merge_commit_checks_only_names_new_to_both_branches(repository):
    repository.write("a.py", "limit = 1\n")
    repository.commit_all()
    repository.run("git", "switch", "-qc", "other")
    repository.write("a.py", "limit = 2\n")
    repository.write("b.py", "def user_total(): pass\n")
    repository.commit_all()
    repository.run("git", "switch", "-q", "main")
    repository.write("a.py", "limit = 3\n")
    repository.commit_all()
    repository.switch_on()
    assert repository.run("git", "merge", "other", check=False).returncode != 0
    repository.write("a.py", "limit = 4\ntmp = 4\n")
    stopped = commit(repository)
    assert stopped.returncode != 0
    assert "a.py:2 tmp" in stopped.stderr and "user_total" not in stopped.stderr
    repository.write("a.py", "limit = 4\n")
    assert commit(repository).returncode == 0


def test_commit_stops_in_a_linked_worktree_and_from_a_subfolder(repository):
    repository.write("folder/start.py", "limit = 1\n")
    repository.commit_all()
    repository.switch_on()
    repository.run("git", "worktree", "add", "-q", "../linked")
    for checkout in (repository.folder, repository.folder.parent / "linked"):
        (checkout / "folder/start.py").write_text("limit = 1\nplan2 = 1\n")
        for command in (("commit", "-am", "change"), ("commit", "start.py", "-m", "change")):
            stopped = repository.run("git", "-C", str(checkout / "folder"), *command, check=False)
            assert stopped.returncode != 0
            assert "folder/start.py:2 plan2" in stopped.stderr
