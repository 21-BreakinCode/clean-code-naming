import json
from pathlib import Path

HOOKS = json.loads((Path(__file__).parents[1] / "hooks/hooks.json").read_text())
COMMAND = HOOKS["hooks"]["Stop"][0]["hooks"][0]["command"]


def end_turn(repository, stop_hook_active=False):
    event = {"hook_event_name": "Stop", "cwd": str(repository.folder), "stop_hook_active": stop_hook_active}
    return repository.run("sh", "-c", COMMAND, stdin=json.dumps(event)).stdout


def read_note(output):
    return json.loads(output)["hookSpecificOutput"]["additionalContext"]


def test_each_bad_name_gives_one_note(repository):
    repository.switch_on()
    repository.write("a.py", "def user_total(): pass\n")
    assert end_turn(repository, stop_hook_active=True) == ""
    assert "a.py:1 user_total" in read_note(end_turn(repository))
    assert end_turn(repository) == ""

    repository.write("b.py", "plan2 = 1\n")
    note = read_note(end_turn(repository))
    assert "b.py:1 plan2" in note and "user_total" not in note
    assert end_turn(repository) == ""


def test_good_names_give_no_output(repository):
    repository.switch_on()
    repository.write("a.py", "def count_users(): pass\n")
    assert end_turn(repository) == ""


def test_a_repository_that_is_not_switched_on_gives_no_output(repository):
    repository.switch_on()
    repository.run("check-naming", "off")
    repository.write("a.py", "def user_total(): pass\n")
    assert end_turn(repository) == ""


def test_a_missing_command_or_repository_gives_no_output(repository):
    repository.write("a.py", "def user_total(): pass\n")
    assert end_turn(repository) == ""
    repository.switch_on()
    (repository.folder / ".git").rename(repository.home / "git")
    assert end_turn(repository) == ""
