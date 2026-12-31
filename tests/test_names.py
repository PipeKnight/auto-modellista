"""Every name that a Python file of this repository uses is defined somewhere. A merge once kept the use of a name and lost its definition."""
import ast
import builtins
from pathlib import Path
import symtable
import unittest

ROOT = Path(__file__).resolve().parents[1]


def undefined(source, name="file"):
    top = symtable.symtable(source, name, "exec")
    if any(isinstance(node, ast.ImportFrom) and node.names[0].name == "*" for node in ast.walk(ast.parse(source))):
        return []
    known = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    known |= set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__class__"}
    tables, used = [top], set()
    while tables:
        table = tables.pop()
        tables += table.get_children()
        for symbol in table.get_symbols():
            if symbol.is_declared_global() and symbol.is_assigned():
                known.add(symbol.get_name())
            elif symbol.is_referenced() and (symbol.is_global() or table is top):
                used.add(symbol.get_name())
    return sorted(used - known)


class Names(unittest.TestCase):
    def test_the_check_itself(self):
        self.assertEqual(undefined("def f(work):\n    return work / revision\n"), ["revision"])
        self.assertEqual(undefined("import os\ndef f():\n    global x\n    x = os.name\ndef g():\n    return x\n"), [])

    def test_repository(self):
        files = [p for folder in ("tools", "tests", "scripts") for p in (ROOT / folder).rglob("*.py")] + list(ROOT.glob("*.py"))
        self.assertGreater(len(files), 10)
        self.assertEqual({p.relative_to(ROOT).as_posix(): found for p in files if (found := undefined(p.read_text(encoding="utf-8"), str(p)))}, {})


if __name__ == "__main__":
    unittest.main()
