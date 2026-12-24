import json

from check_naming.cli import MAX_TURN_END_FILES


def read_note(output):
    return json.loads(output)["hookSpecificOutput"]["additionalContext"]


def test_a_fresh_repository_gives_one_note_per_bad_name(repository):
    repository.write("a.py", "def user_total(): pass\n")
    assert repository.end_turn(stop_hook_active=True) == ""
    assert "a.py:1 user_total" in read_note(repository.end_turn())
    assert repository.end_turn() == ""

    repository.write("b.py", "plan2 = 1\n")
    note = read_note(repository.end_turn())
    assert "b.py:1 plan2" in note and "user_total" not in note
    assert repository.end_turn() == ""


def test_the_plugin_installs_nothing_by_itself(repository):
    repository.write("a.py", "def user_total(): pass\n")
    repository.run_hook("SessionStart", source="startup")
    assert "user_total" in repository.end_turn()
    assert not (repository.folder / ".git/hooks/pre-commit").exists()
    assert not (repository.home / ".local/bin/check-naming").exists()
    assert not (repository.home / "uv-tools").exists()


def test_good_names_give_no_output(repository):
    repository.write("a.py", "def count_users(): pass\n")
    assert repository.end_turn() == ""


def test_a_folder_outside_git_gives_no_output(repository):
    (repository.folder / ".git").rename(repository.home / "git")
    repository.write("a.py", "def user_total(): pass\n")
    assert repository.end_turn() == ""


def test_a_read_only_repository_still_gives_the_note(repository):
    repository.write("old.py", "limit = 1\n")
    repository.commit_all()
    (repository.folder / "old.py").unlink()
    repository.write("a.py", "def user_total(): pass\n")
    repository.run("chmod", "-R", "a-w", ".git")
    try:
        assert "user_total" in read_note(repository.end_turn())
        repository.write("a.py", "def count_users(): pass\n")
        assert repository.end_turn() == ""
    finally:
        repository.run("chmod", "-R", "u+w", ".git")


def test_a_deleted_folder_gives_no_output(repository):
    assert repository.end_turn(folder=repository.home / "deleted") == ""


def test_a_very_large_change_is_skipped(repository):
    repository.write("a.py", "def user_total(): pass\n")
    assert "user_total" in read_note(repository.end_turn())

    for number in range(MAX_TURN_END_FILES):
        repository.write(f"many/file{number}.py", "")
    repository.write("b.py", "plan2 = 1\n")
    assert repository.end_turn() == ""

    repository.run("rm", "-r", "many")
    note = read_note(repository.end_turn())
    assert "plan2" in note and "user_total" not in note
