import json


def test_a_session_start_without_uv_gives_one_warning(repository):
    assert repository.run_hook("SessionStart", source="startup").stdout == ""
    repository.remove_uv_from_path()
    warning = repository.run_hook("SessionStart", source="startup").stdout
    assert "uv" in json.loads(warning)["systemMessage"].split()


def test_a_turn_end_without_uv_gives_no_output(repository):
    repository.write("a.py", "def user_total(): pass\n")
    repository.remove_uv_from_path()
    assert repository.end_turn() == ""


def test_a_failed_check_never_keeps_claude_from_ending_its_turn(repository):
    repository.environment["CLAUDE_PLUGIN_ROOT"] = str(repository.home / "missing")
    assert repository.run_hook("Stop", check=False, stop_hook_active=False).returncode == 1
