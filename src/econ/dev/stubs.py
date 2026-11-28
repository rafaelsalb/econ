"""Build the tree the red/green gate runs against.

Red means a test *fails* against the base behaviour. A base commit that merely
lacks a new name cannot show that, so the patch's new names are added to the
base with no implementation:

* a new module keeps the patch's declarations; every function body raises
  `NotImplementedError` and module-level literals become `None`;
* an existing module keeps its base code and gains the patch's new imports,
  functions, classes and methods (bodies raising) and new constants (`None`).

A test that only imports a new name therefore passes here, and the gate rejects
it. A test that uses the new behaviour fails.
"""

from __future__ import annotations

import ast

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _unimplemented(node: ast.AST) -> ast.AST:
    node.body = [ast.parse("raise NotImplementedError").body[0]]
    return node


def _stub_all(tree: ast.Module) -> ast.Module:
    for node in ast.walk(tree):
        if isinstance(node, _FUNCTIONS):
            _unimplemented(node)
    return tree


def _blank_literals(tree: ast.Module) -> ast.Module:
    """Data is behaviour too: a table the patch adds must not exist on base."""
    for node in tree.body:
        names = _targets(node)
        if not names or node.value is None or any(n.startswith("__") for n in names):
            continue
        try:
            ast.literal_eval(node.value)
        except ValueError:
            continue
        node.value = ast.Constant(value=None)
    return tree


def _targets(node: ast.stmt) -> list[str]:
    if isinstance(node, ast.Assign):
        return [t.id for t in node.targets if isinstance(t, ast.Name)]
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target.id]
    return []


def _defined(body: list[ast.stmt]) -> set[str]:
    names: set[str] = set()
    for node in body:
        if isinstance(node, (*_FUNCTIONS, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name).split(".")[0] for a in node.names)
        else:
            names.update(_targets(node))
    return names


def _merge(base: list[ast.stmt], patch: list[ast.stmt]) -> None:
    present = _defined(base)
    classes = {n.name: n for n in base if isinstance(n, ast.ClassDef)}
    for node in patch:
        if isinstance(node, ast.ClassDef) and node.name in classes:
            _merge(classes[node.name].body, node.body)
        elif isinstance(node, (*_FUNCTIONS, ast.ClassDef)):
            if node.name not in present:
                base.append(_stub_all(ast.Module(body=[node], type_ignores=[])).body[0])
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if _defined([node]) - present:
                base.append(node)
        else:
            for name in _targets(node):
                if name not in present:
                    base.append(ast.parse(f"{name} = None").body[0])


def stub_source(base: str | None, patch: str) -> str | None:
    """Stubbed source for one module, or None to leave the base file alone."""
    try:
        patched = ast.parse(patch)
        if base is None:
            return ast.unparse(_blank_literals(_stub_all(patched))) + "\n"
        original = ast.parse(base)
    except SyntaxError:
        return None
    before = len(ast.dump(original))
    _merge(original.body, patched.body)
    if len(ast.dump(original)) == before:
        return None
    return ast.unparse(ast.fix_missing_locations(original)) + "\n"
