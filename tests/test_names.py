"""Every name that a Python file of this repository uses is defined: in the file itself, or in the module of ours that it is taken from. Merges have
kept the use of a name and lost its definition, once within a file and once in another module."""
import ast
import builtins
from pathlib import Path
import symtable
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = {"__file__", "__name__", "__doc__", "__spec__", "__dict__", "__path__"}


def parts(top):
    """What the top level of a file defines, functions with "global" included, and which global names it uses."""
    known = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    tables, used = [top], set()
    while tables:
        table = tables.pop()
        tables += table.get_children()
        for symbol in table.get_symbols():
            if symbol.is_declared_global() and symbol.is_assigned():
                known.add(symbol.get_name())
            elif symbol.is_referenced() and (symbol.is_global() or table is top):
                used.add(symbol.get_name())
    return known, used


def undefined(source, name="file"):
    if any(isinstance(node, ast.ImportFrom) and node.names[0].name == "*" for node in ast.walk(ast.parse(source))):
        return []
    known, used = parts(symtable.symtable(source, name, "exec"))
    return sorted(used - known - set(dir(builtins)) - MODULE - {"__class__"})


def missing(source, modules):
    """module.name for every name that the file takes from one of modules (module name: names that it defines) and that is not there."""
    tree, found, ours, own = ast.parse(source), set(), {}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name in modules:
                    ours[item.asname or item.name] = item.name
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module in modules:
            found |= {f"{node.module}.{item.name}" for item in node.names if item.name not in modules[node.module] | MODULE | {"*"}}
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            own.add(node.id)
        elif isinstance(node, ast.arg):
            own.add(node.arg)
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and isinstance(node.value, ast.Name) and
                node.value.id in ours and node.value.id not in own):  # not where the file has a variable of the same name
            module = ours[node.value.id]
            if node.attr not in modules[module] | MODULE:
                found.add(f"{module}.{node.attr}")
    return sorted(found)


def repository():
    return [p for folder in ("tools", "tests", "scripts") for p in sorted((ROOT / folder).rglob("*.py"))] + sorted(ROOT.glob("*.py"))


class Names(unittest.TestCase):
    def test_the_check_itself(self):
        self.assertEqual(undefined("def f(work):\n    return work / revision\n"), ["revision"])
        self.assertEqual(undefined("import os\ndef f():\n    global x\n    x = os.name\ndef g():\n    return x\n"), [])
        modules = {"sdk": {"REV"}}
        self.assertEqual(missing("import sdk\nprint(sdk.REV, sdk.SOURCES)\n", modules), ["sdk.SOURCES"])
        self.assertEqual(missing("import sdk as s\nfrom sdk import REV, other\ns.gone()\n", modules), ["sdk.gone", "sdk.other"])
        self.assertEqual(missing("import sdk, os\nsdk.fake = 1\nprint(sdk.__file__, os.sep)\n", modules), [])

    def test_repository(self):
        texts = {p: p.read_text(encoding="utf-8") for p in repository()}
        self.assertGreater(len(texts), 10)
        modules = {}
        for path, text in texts.items():
            modules.setdefault(path.stem, set()).update(parts(symtable.symtable(text, str(path), "exec"))[0])
        found = {p.relative_to(ROOT).as_posix(): names for p, text in texts.items() if (names := undefined(text, str(p)) + missing(text, modules))}
        self.assertEqual(found, {})


if __name__ == "__main__":
    unittest.main()
