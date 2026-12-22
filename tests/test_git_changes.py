import pytest

from check_naming.git_changes import find_added_faults
from check_naming.repository import find_repository


def added(repository, staged=False):
    return [(fault.path, fault.line, fault.name) for fault in find_added_faults(find_repository(repository.folder), staged=staged)]


def test_flags_a_new_name_in_a_tracked_file(repository):
    repository.write("a.py", "limit = 1\n")
    repository.commit_all()
    repository.write("a.py", "limit = 1\ndef user_total(): pass\n")
    assert added(repository) == [("a.py", 2, "user_total")]


def test_flags_a_name_in_an_untracked_file(repository):
    repository.write("limit.py", "limit = 1\n")
    repository.commit_all()
    repository.write("folder with space/é.py", "def user_total(): pass\n")
    assert added(repository) == [("folder with space/é.py", 1, "user_total")]
    assert added(repository, staged=True) == []


def test_ignores_an_old_name_on_an_edited_line(repository):
    repository.write("a.py", "def user_total(): pass\n")
    repository.commit_all()
    repository.write("a.py", "\ndef user_total(cart): pass\n")
    assert added(repository) == []


def test_ignores_old_names_in_a_moved_file(repository):
    repository.write("a.py", "def user_total(): pass\n" + "limit = 1\n" * 9)
    repository.commit_all()
    repository.run("git", "mv", "a.py", "b.py")
    assert added(repository) == added(repository, staged=True) == []


def test_ignores_old_names_in_a_file_that_gets_a_new_suffix(repository):
    repository.write("build", "user_total() { :; }\n" + "limit=1\n" * 9)
    repository.commit_all()
    repository.run("git", "mv", "build", "build.sh")
    assert added(repository) == added(repository, staged=True) == []


@pytest.mark.parametrize("folder", ["nested", "chart.js"])
@pytest.mark.parametrize("has_commit", [True, False])
def test_a_nested_repository_gives_no_git_output(repository, capfd, has_commit, folder):
    repository.write("old.py", "limit = 1\n")
    repository.commit_all()
    (repository.folder / "old.py").unlink()
    repository.write(f"{folder}/a.py", "def user_total(): pass\n")
    repository.run("git", "init", "-q", folder)
    if has_commit:
        repository.run("git", "-C", folder, "add", "-A")
        repository.run("git", "-C", folder, "-c", "user.name=T", "-c", "user.email=t@example.com",
                       "commit", "-qm", "start")
    repository.write("[a]*.py", "plan2 = 1\n")
    assert added(repository) == [("[a]*.py", 1, "plan2")]
    assert capfd.readouterr() == ("", "")


def test_ignores_old_names_in_a_file_moved_without_git(repository):
    repository.write("a.py", "def user_total(): pass\n" + "limit = 1\n" * 9)
    repository.commit_all()
    (repository.folder / "a.py").rename(repository.folder / "b.py")
    assert added(repository) == []


def test_staged_check_reads_the_index_only(repository):
    repository.write("a.py", "limit = 1\n")
    repository.commit_all()
    repository.write("a.py", "limit = 1\nplan2 = 1\n")
    repository.run("git", "add", "a.py")
    repository.write("a.py", "limit = 1\nplan2 = 1\ndef user_total(): pass\n")
    assert added(repository, staged=True) == [("a.py", 2, "plan2")]


def test_works_before_the_first_commit(repository):
    repository.write("a.py", "def user_total(): pass\n")
    assert added(repository) == [("a.py", 1, "user_total")]
    repository.run("git", "add", "a.py")
    assert added(repository, staged=True) == [("a.py", 1, "user_total")]


def test_ignores_a_submodule_named_like_a_source_file(repository):
    submodule = repository.folder / "chart.js"
    submodule.mkdir()
    repository.write("chart.js/a.py", "limit = 1\n")
    for command in (("init", "-q"), ("add", "-A"),
                    ("-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-qm", "start")):
        repository.run("git", "-C", "chart.js", *command)
    repository.run("git", "add", "-A")
    assert added(repository, staged=True) == added(repository) == []


def test_checks_an_untracked_file_outside_the_sparse_checkout(repository):
    repository.write("kept/old.py", "limit = 1\n")
    repository.write("hidden/a.py", "limit = 1\n")
    repository.commit_all()
    repository.run("git", "sparse-checkout", "set", "kept")
    (repository.folder / "kept/old.py").unlink()
    repository.write("hidden/b.py", "plan2 = 1\n")
    assert added(repository) == [("hidden/b.py", 1, "plan2")]


def test_a_sparse_index_gives_no_git_output(repository, capfd):
    repository.write("kept/old.py", "limit = 1\n")
    repository.write("hidden/deep/a.py", "limit = 1\n")
    repository.commit_all()
    repository.run("git", "sparse-checkout", "set", "--cone", "--sparse-index", "kept")
    repository.write("hidden/deep/b.py", "limit = 1\n")
    assert added(repository) == []
    assert capfd.readouterr() == ("", "")


def test_works_in_a_clone_without_an_index(repository):
    repository.write("a.py", "limit = 1\n")
    repository.commit_all()
    (repository.folder / ".git/index").unlink()
    (repository.folder / "a.py").unlink()
    repository.write("b.py", "plan2 = 1\n")
    assert added(repository) == [("b.py", 1, "plan2")]


def test_skips_a_file_that_the_sparse_checkout_removed_before_the_first_commit(repository):
    repository.write("kept/a.py", "plan2 = 1\n")
    repository.write("hidden/b.py", "limit = 1\n")
    repository.run("git", "add", "-A")
    repository.run("git", "sparse-checkout", "set", "kept")
    assert not (repository.folder / "hidden/b.py").exists()
    assert added(repository) == [("kept/a.py", 1, "plan2")]


def test_merge_ignores_names_of_the_other_branch_in_a_file_we_renamed(repository):
    lines = "".join(f"limit_{letter} = 1\n" for letter in "abcdefghij")
    repository.write("a.py", lines)
    repository.commit_all()
    repository.run("git", "switch", "-qc", "other")
    repository.write("a.py", lines + "tmp = 1\n")
    repository.commit_all()
    repository.run("git", "switch", "-q", "main")
    repository.run("git", "mv", "a.py", "b.py")
    repository.commit_all()
    repository.run("git", "merge", "--no-commit", "--no-ff", "other")
    assert "tmp" in (repository.folder / "b.py").read_text()
    assert added(repository) == added(repository, staged=True) == []
    repository.write("b.py", lines + "tmp = 1\nplan2 = 1\n")
    assert added(repository) == [("b.py", 12, "plan2")]


def test_leaves_the_index_unchanged(repository):
    repository.write("a.py", "def user_total(): pass\n")
    added(repository)
    assert repository.run("git", "status", "--porcelain").stdout == "?? a.py\n"
