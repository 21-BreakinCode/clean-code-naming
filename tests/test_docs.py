import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
OLD_STATEMENTS = ("nothing is checked until", "off until you type", "switched on", "switch it on", "檢查預設關閉", "才會開啟")


def read(path):
    return (ROOT / path).read_text()


def test_no_text_says_that_the_check_starts_off():
    for path in ("README.md", "catalog/content.json", "catalog/content.zh-TW.json",
                 "skills/check-naming/SKILL.md", "hooks/hooks.json"):
        found = [statement for statement in OLD_STATEMENTS if statement in read(path).lower()]
        assert not found, f"{path}: {found}"


def test_the_readme_explains_the_new_default():
    readme = read("README.md")
    assert "on in every git repository" in readme
    assert ".git/info/check-naming-off" in readme


def test_the_catalog_says_that_the_commit_block_needs_on():
    english = json.loads(read("catalog/content.json"))
    chinese = json.loads(read("catalog/content.zh-TW.json"))
    for summary, stop, phrase in ((english["summary"], ". ", "To also stop a commit"),
                                  (chinese["summary"]["text"], "。", "若也要擋下 commit")):
        sentence = next(sentence for sentence in summary.split(stop) if phrase in sentence)
        assert "check-naming on`" in sentence
    for field in ("tagline", "summary"):
        assert chinese[field]["translatedFrom"] == english[field]


def test_all_versions_match_the_newest_changelog_entry():
    released = read("CHANGELOG.md").split("\n## ")[1].split()[0]
    packages = tomllib.loads(read("uv.lock"))["package"]
    versions = [
        json.loads(read(".claude-plugin/plugin.json"))["version"],
        tomllib.loads(read("pyproject.toml"))["project"]["version"],
        next(package["version"] for package in packages if package["name"] == "check-naming"),
    ]
    assert versions == [released] * 3
