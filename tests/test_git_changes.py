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


def test_leaves_the_index_unchanged(repository):
    repository.write("a.py", "def user_total(): pass\n")
    added(repository)
    assert repository.run("git", "status", "--porcelain").stdout == "?? a.py\n"
