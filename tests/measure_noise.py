"""Measures how many existing names of real repositories the two rules flag. It only reads."""

import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from check_naming import naming_rules
from check_naming.declared_names import find_declarations
from check_naming.git_changes import is_checked_path, is_readable_source

FUNCTION_LIMITS = (0.25, 0.32)
VARIABLE_LIMITS = (0.003, 0.008)


def measure(repository):
    paths = subprocess.check_output(["git", "-C", repository, "ls-files", "-z"], text=True).split("\0")
    checked, flagged, flagged_without_allowed_words = Counter(), Counter(), 0
    allowed_words = naming_rules.ALLOWED_FIRST_WORDS
    for path in filter(is_checked_path, filter(None, paths)):
        file = Path(repository, path)
        if file.is_symlink() or not file.is_file() or not is_readable_source(source := file.read_bytes()):
            continue
        for declaration in find_declarations(path, source):
            if declaration.kind == "function" and naming_rules.is_exempt_from_verb_rule(declaration):
                continue
            checked[declaration.kind] += 1
            if naming_rules.find_fault(declaration):
                flagged[declaration.kind, declaration.name] += 1
            if declaration.kind == "function":
                naming_rules.ALLOWED_FIRST_WORDS = frozenset()
                flagged_without_allowed_words += naming_rules.find_fault(declaration) is not None
                naming_rules.ALLOWED_FIRST_WORDS = allowed_words
    return checked, flagged, flagged_without_allowed_words


def main():
    checked, flagged, flagged_without_allowed_words = Counter(), Counter(), 0
    with ProcessPoolExecutor() as pool:
        for repository, (names, faults, control) in zip(sys.argv[1:], pool.map(measure, sys.argv[1:])):
            print(f"{Path(repository).name}: {names['function']} functions, {names['variable']} variables checked")
            checked += names
            flagged += faults
            flagged_without_allowed_words += control

    rates = {}
    for kind in ("function", "variable"):
        faults = Counter({name: count for (found_kind, name), count in flagged.items() if found_kind == kind})
        rates[kind] = faults.total() / checked[kind]
        print(f"{kind}s flagged: {faults.total()} of {checked[kind]} ({rates[kind]:.2%})")
        print("  most flagged:", ", ".join(f"{name} x{count}" for name, count in faults.most_common(20)))
    control_rate = flagged_without_allowed_words / checked["function"]
    print(f"functions flagged without the allowed first words: {control_rate:.2%}")

    assert FUNCTION_LIMITS[0] <= rates["function"] <= FUNCTION_LIMITS[1]
    assert VARIABLE_LIMITS[0] <= rates["variable"] <= VARIABLE_LIMITS[1]
    assert control_rate > FUNCTION_LIMITS[1]


if __name__ == "__main__":
    main()
