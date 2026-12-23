import pytest

from check_naming.declared_names import find_declarations

FIXTURES = {
    "a.py": (
        "total = 1\nlimit: int = 2\nleft, right = 1, 2\n"
        "class Cart:\n    def add(self, item): self.items = item\n"
        "    @property\n    def size(self): return 1\n"
        "async def fetch(): pass\n",
        [("function", "add"), ("function", "fetch"), ("function", "size")],
        [("variable", "limit"), ("variable", "total")],
    ),
    "a.js": (
        "const total = 1; let {left} = x; const load = () => 1; var save = function () {};\n"
        "function* walk() {}\nclass Cart { constructor() {} get size() { return 1 } add() {} close = () => 1 }\n",
        [("function", name) for name in ("add", "close", "constructor", "load", "save", "size", "walk")],
        [("variable", "total")],
    ),
    "a.ts": (
        "const total: number = 1;\nfunction load(id: string): void {}\nclass Cart { private close = () => 1; add(): void {} }\n",
        [("function", "add"), ("function", "close"), ("function", "load")],
        [("variable", "total")],
    ),
    "a.tsx": (
        "const total = 1;\nfunction Card() { return <b>{total}</b> }\nconst load = async () => 1;\n",
        [("function", "Card"), ("function", "load")],
        [("variable", "total")],
    ),
    "a.sh": (
        "total=1\nload() { local count=2; }\nfunction save { :; }\n",
        [("function", "load"), ("function", "save")],
        [("variable", "count"), ("variable", "total")],
    ),
    "a.go": (
        "package a\nconst limit = 1\nvar total int\nfunc load() { count, err := 1, 2; _ = count }\nfunc (c Cart) Add() {}\n",
        [("function", "Add"), ("function", "load")],
        [("variable", name) for name in ("count", "err", "limit", "total")],
    ),
}


@pytest.mark.parametrize("path", FIXTURES)
def test_finds_the_exact_declarations(path):
    source, functions, variables = FIXTURES[path]
    found = sorted({(found.kind, found.name) for found in find_declarations(path, source.encode())})
    assert found == functions + variables


@pytest.mark.parametrize("path", ["a.js", "a.ts"])
def test_finds_private_methods_and_function_fields(path):
    source = b"class A { #load() {} #save = () => 1; close = function () {}; get #size() { return 1 } limit = 1 }"
    assert sorted(found.name for found in find_declarations(path, source)) == ["close", "load", "save", "size"]


def test_reports_the_line_of_a_declaration():
    [declaration] = find_declarations("a.py", b"\n\ntotal = 1\n")
    assert declaration.line == 3


def test_an_unknown_language_has_no_declarations():
    assert find_declarations("a.rb", b"total = 1") == []
