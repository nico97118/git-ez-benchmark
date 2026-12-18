"""Behavioral probes run only in the offline evaluation container."""
import ast
from pathlib import Path
import json
import sys

sys.path.insert(0, '/repository')
checks = []


def check(key, description, probe, category='functional'):
    try:
        passed = probe()
        diagnostic = ''
    except Exception as error:
        passed = False
        diagnostic = type(error).__name__
    checks.append(dict(id=key, description=description, category=category,
                       status='PASS' if passed else 'FAIL', diagnostic=diagnostic))


def load():
    global mi
    import more_itertools as mi
    return True


def strict_counts():
    try:
        mi.sample(iter('abc'), 4, counts=[1, 0, 2], strict=True)
    except ValueError:
        return sorted(mi.sample('abc', 3, counts=[1, 0, 2], strict=True)) == list('acc')
    return False


def public_types():
    tree = ast.parse(Path('more_itertools/more.pyi').read_text())
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    exports = next(ast.literal_eval(node.value) for node in tree.body
                   if isinstance(node, ast.Assign) and any(
                       getattr(t, 'id', '') == '__all__' for t in node.targets))
    return {'derangements', 'derangements_by_value', 'distinct_derangements',
            'distinct_derangements_by_value'} <= functions.intersection(exports)


def duplicates():
    repeated = [(1, 0, 0), (1, 0, 0)]
    return (list(mi.derangements_by_value(iter([0, 0, 1]))) == repeated
            and list(mi.distinct_derangements_by_value([0, 0, 1])) == repeated[:1]
            and list(mi.distinct_derangements('aabb')) == [('b', 'b', 'a', 'a')])


check('import', 'Package imports with its public exports', load, 'validity')
check('position', 'Exclude original positions for partial assignments',
      lambda: sorted(mi.derangements([0, 2, 3], 2)) == [(2, 0), (2, 3), (3, 0)])
check('value', 'Value exclusion differs from position exclusion',
      lambda: sorted(mi.derangements_by_value([0, 2, 3], 2)) == [(2, 0), (2, 3), (3, 0), (3, 2)])
check('duplicates', 'Preserve multiplicity unless distinct results were requested', duplicates)
check('stubs', 'All four APIs are declared and publicly exported in the stub', public_types)
check('counts', 'Strict sampling honors the effective population size', strict_counts)
print(json.dumps(dict(schema_version=1, checks=checks)))
