"""Finds the functions and variables that a source file declares."""

from dataclasses import dataclass
from functools import cache
from importlib import import_module
from pathlib import PurePath

from tree_sitter import Language, Node, Parser, Query, QueryCursor

PYTHON_QUERY = """
(function_definition name: (identifier) @function)
(assignment left: (identifier) @variable)
"""
JAVASCRIPT_QUERY = """
(function_declaration name: (identifier) @function)
(generator_function_declaration name: (identifier) @function)
(method_definition name: [(property_identifier) (private_property_identifier)] @function)
(variable_declarator name: (identifier) @function
  value: [(arrow_function) (function_expression) (generator_function)])
(variable_declarator name: (identifier) @variable)
"""
FUNCTION_FIELD = """[(property_identifier) (private_property_identifier)] @function
  value: [(arrow_function) (function_expression) (generator_function)])"""
JAVASCRIPT_FIELD_QUERY = "(field_definition property: " + FUNCTION_FIELD
TYPESCRIPT_FIELD_QUERY = "(public_field_definition name: " + FUNCTION_FIELD
SHELL_QUERY = """
(function_definition name: (word) @function)
(variable_assignment name: (variable_name) @variable)
"""
GO_QUERY = """
(function_declaration name: (identifier) @function)
(method_declaration name: (field_identifier) @function)
(short_var_declaration left: (expression_list (identifier) @variable))
(var_spec name: (identifier) @variable)
(const_spec name: (identifier) @variable)
"""

JAVASCRIPT = ("tree_sitter_javascript", "language", JAVASCRIPT_QUERY + JAVASCRIPT_FIELD_QUERY)
GRAMMAR_BY_SUFFIX = {
    ".py": ("tree_sitter_python", "language", PYTHON_QUERY),
    ".js": JAVASCRIPT,
    ".jsx": JAVASCRIPT,
    ".mjs": JAVASCRIPT,
    ".ts": ("tree_sitter_typescript", "language_typescript", JAVASCRIPT_QUERY + TYPESCRIPT_FIELD_QUERY),
    ".tsx": ("tree_sitter_typescript", "language_tsx", JAVASCRIPT_QUERY + TYPESCRIPT_FIELD_QUERY),
    ".sh": ("tree_sitter_bash", "language", SHELL_QUERY),
    ".go": ("tree_sitter_go", "language", GO_QUERY),
}
JAVASCRIPT_FAMILY = frozenset({".js", ".jsx", ".mjs", ".ts", ".tsx"})


@dataclass(frozen=True)
class Declaration:
    kind: str
    name: str
    line: int
    suffix: str
    is_property: bool = False


@cache
def load_grammar(suffix: str) -> tuple[Parser, Query]:
    module, language_function, query = GRAMMAR_BY_SUFFIX[suffix]
    language = Language(getattr(import_module(module), language_function)())
    return Parser(language), Query(language, query)


def is_property(name_node: Node) -> bool:
    function = name_node.parent
    if function.type == "method_definition":
        return any(child.type in ("get", "set") for child in function.children)
    if function.parent is None or function.parent.type != "decorated_definition":
        return False
    decorators = [child.text.decode() for child in function.parent.children if child.type == "decorator"]
    return any(text.endswith(("property", ".setter", ".deleter")) for text in decorators)


def find_declarations(path: str, source: bytes) -> list[Declaration]:
    suffix = PurePath(path).suffix
    if suffix not in GRAMMAR_BY_SUFFIX:
        return []
    parser, query = load_grammar(suffix)
    captures = QueryCursor(query).captures(parser.parse(source).root_node)
    functions = captures.get("function", [])
    function_starts = {node.start_byte for node in functions}
    variables = [node for node in captures.get("variable", []) if node.start_byte not in function_starts]
    return [
        Declaration(kind, node.text.decode(errors="replace").removeprefix("#"), node.start_point[0] + 1, suffix,
                    kind == "function" and is_property(node))
        for kind, nodes in (("function", functions), ("variable", variables))
        for node in nodes
    ]
