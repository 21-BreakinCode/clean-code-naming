import pytest

from check_naming.declared_names import find_declarations
from check_naming.naming_rules import AllowList, find_fault


def faulty_names(path, source):
    return {found.name for found in find_declarations(path, source.encode()) if find_fault(found)}


@pytest.mark.parametrize("path, source, name", [
    ("a.py", "def user_total(): pass", "user_total"),
    ("a.py", "def _user_total(): pass", "_user_total"),
    ("a.js", "const statusOf = () => 1", "statusOf"),
    ("a.go", "package a\nfunc HTTPStatus() {}", "HTTPStatus"),
    ("a.sh", "repo_roots() { :; }", "repo_roots"),
    ("a.py", "plan2 = 1", "plan2"),
    ("a.py", "column_1 = 1", "column_1"),
    ("a.py", "items3 = 1", "items3"),
    ("a.py", "ITEMS3 = 1", "ITEMS3"),
    ("a.py", "lines3 = 1", "lines3"),
    ("a.py", "tmp = 1", "tmp"),
    ("a.sh", "TMP=1", "TMP"),
    ("a.js", "let data = 1", "data"),
    ("a.py", "v2 = 1", "v2"),
    ("a.py", "résumé2 = 1", "résumé2"),
    ("a.py", "合計_2 = 1", "合計_2"),
    ("a.js", "function userTotalé() {}", "userTotalé"),
    ("a.py", "def 合計(): pass", "合計"),
    ("a.js", "class A { #userTotal() {} }", "userTotal"),
])
def test_flags_a_bad_name(path, source, name):
    assert faulty_names(path, source) == {name}


@pytest.mark.parametrize("path, source", [
    ("a.py", "def is_ready(): pass"),
    ("a.py", "def to_json(): pass"),
    ("a.py", "def upsert_user(): pass"),
    ("a.py", "class A:\n  @property\n  def size(self): pass\n  @size.setter\n  def size(self, new): pass"),
    ("a.py", "class A:\n  @functools.cached_property\n  def size(self): pass"),
    ("a.py", "class A:\n  def __len__(self): pass"),
    ("a.js", "class A { constructor() {} }"),
    ("a.js", "class A { get size() { return 1 } }"),
    ("a.tsx", "function UserCard() { return <b/> }"),
    ("a.go", "package a\nfunc parseURL() {}\nfunc TestTotal() {}"),
    ("a.py", "caféSha256 = 1\nJSONIPv4 = 1"),
    ("a.py", "JSONBase64 = 1\nparseXMLUtf8 = 1\nhmacHMACSha256 = 1"),
    ("a.js", "const $md5 = 1"),
    ("a.py", "getIPv4 = 1\nuseOAuth2 = 1\nsha_256 = 1\nfileMd5 = 1\nHASH_SHA256 = 1"),
    ("a.go", "package a\nfunc parse() { localIPv4 := 1 }"),
    ("a.py", "sha256 = 1\nutf8 = 1\nsecret_b64 = 1\nIPV4 = 1"),
    ("a.py", "x1 = 1\ny2 = 1\nresult = 1\nitem = 1\ninfo = 1\n_ = 1"),
])
def test_passes_a_good_name(path, source):
    assert faulty_names(path, source) == set()


def test_allow_list_takes_names_wildcards_and_comments(tmp_path):
    allow_file = tmp_path / ".check-naming-allow"
    allow_file.write_text("# shell namespace\nar_*\nplan2\n")
    allowed = AllowList.read(allow_file)
    assert allowed.covers("ar_log") and allowed.covers("plan2")
    assert not allowed.covers("user_total")
    assert not AllowList.read(tmp_path / "missing").covers("plan2")


def test_allow_list_reads_a_byte_order_mark_and_other_encodings(tmp_path):
    allow_file = tmp_path / ".check-naming-allow"
    allow_file.write_bytes(b"\xef\xbb\xbfplan2\n# caf\xe9\n")
    assert AllowList.read(allow_file).covers("plan2")


def test_allowed_and_minified_names_are_not_reported(repository):
    from check_naming.git_changes import find_added_faults
    from check_naming.repository import find_repository

    repository.write(".check-naming-allow", "ar_*\n")
    repository.write("a.sh", "ar_log() { :; }\n")
    for path in ("lib.min.js", "vendor/a.js", "dist/a.js", "node_modules/a/a.js"):
        repository.write(path, "function userTotal() {}\n")
    repository.write("long.js", "function userTotal() {}\n//" + "x" * 2001)
    repository.write("big.js", "function userTotal() {}\n" + "// line\n" * 40_000)
    repository.write("kept.js", "function userTotal() {}\n")
    assert [fault.path for fault in find_added_faults(find_repository(repository.folder), staged=False)] == ["kept.js"]
