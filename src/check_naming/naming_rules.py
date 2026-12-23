"""Decides whether a declared name is bad, and which names are allowed anyway."""

import re
from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path
from typing import NamedTuple

from check_naming.declared_names import JAVASCRIPT_FAMILY, Declaration

VERB_FAULT = "start the function name with a verb"
VAGUE_FAULT = "say what the variable holds"
COUNTER_FAULT = "replace the number with a meaning"

ALLOWED_FIRST_WORDS = frozenset(
    "is has can should will did was are to from on with as by new main test before after".split()
)
VAGUE_NAMES = frozenset("tmp temp data obj val foo bar stuff thing".split())
TECHNICAL_WORDS = frozenset(
    "sha1 sha256 sha384 sha512 md5 utf8 utf16 utf32 base32 base64 b64 ipv4 ipv6 mp3 mp4 h264 h265 "
    "bm25 bcp47 iso8601 rfc3339 oauth2 http2 http3 s3 ec2 x86 x64 es5 es6 win32 "
    "x0 x1 x2 x3 y0 y1 y2 y3 z0 z1 z2 z3 "
    "int8 int16 int32 int64 uint8 uint16 uint32 uint64 float32 float64".split()
)
WORD_PATTERN = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
COUNTER_PATTERN = re.compile(r"[^\W\d_]_?\d+$")
WORD_START = r"(?:^|_|\$|(?=IPv)|(?<=[^\WA-Z_])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z]))"
TECHNICAL_ENDING_PATTERN = re.compile(
    WORD_START + "(?i:" + "|".join(re.sub(r"(?=\d+$)", "_?", word, count=1) for word in TECHNICAL_WORDS) + ")$"
)


@cache
def read_verbs() -> frozenset[str]:
    word_folder = Path(__file__).parent / "words"
    lines = [
        line
        for file_name in ("wordnet_verbs.txt", "code_verbs.txt")
        for line in (word_folder / file_name).read_text().splitlines()
    ]
    return frozenset(line for line in lines if not line.startswith("#"))


def is_exempt_from_verb_rule(declaration: Declaration) -> bool:
    name = declaration.name
    if declaration.is_property:
        return True
    if declaration.suffix in JAVASCRIPT_FAMILY:
        return name == "constructor" or name[0].isupper()
    return declaration.suffix == ".py" and name.startswith("__") and name.endswith("__")


def find_fault(declaration: Declaration) -> str | None:
    name = declaration.name
    if declaration.kind == "function":
        words = WORD_PATTERN.findall(name)
        if is_exempt_from_verb_rule(declaration) or not any(map(str.isalpha, name)):
            return None
        first_word = words[0].lower() if words else name
        return None if first_word in ALLOWED_FIRST_WORDS or first_word in read_verbs() else VERB_FAULT
    if name.strip("_").lower() in VAGUE_NAMES:
        return VAGUE_FAULT
    return COUNTER_FAULT if ends_in_counter(name) else None


def ends_in_counter(name: str) -> bool:
    return bool(COUNTER_PATTERN.search(name)) and not TECHNICAL_ENDING_PATTERN.search(name)


class AllowList(NamedTuple):
    patterns: tuple[str, ...]

    @classmethod
    def read(cls, allow_file: Path) -> "AllowList":
        if not allow_file.is_file():
            return cls(())
        lines = [line.strip() for line in allow_file.read_text("utf-8-sig", errors="replace").splitlines()]
        return cls(tuple(line for line in lines if line and not line.startswith("#")))

    def covers(self, name: str) -> bool:
        return any(fnmatchcase(name, pattern) for pattern in self.patterns)
