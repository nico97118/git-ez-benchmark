"""Behavioral probes run only in the offline evaluation container."""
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


class Stream:
    def __iter__(self):
        return iter(range(8))

    def __len__(self):
        raise TypeError('Length is unknown until consumption')


def strict(operation):
    try:
        list(operation())
    except ValueError:
        return True
    return False


check('import', 'Package imports after removal of legacy helpers', load, 'validity')
check('tail', 'Stream with an unavailable length yields the last three items',
      lambda: list(mi.tail(3, Stream())) == [5, 6, 7])
check('empty', 'A zero-length tail consumes no result',
      lambda: list(mi.tail(0, iter(range(5)))) == [])
check('exports', 'Deprecated package exports stay removed',
      lambda: not any(hasattr(mi, name) for name in ('pairwise', 'zip_equal', 'UnequalIterablesError')))
check('windows', 'Sliding windows still work with the standard pairwise implementation',
      lambda: list(mi.sliding_window(iter('abc'), 2)) == [('a', 'b'), ('b', 'c')])
check('transpose', 'Ragged rows must not be silently truncated',
      lambda: strict(lambda: mi.transpose([[1, 2], [3]])))
check('group', 'Strict grouping rejects a trailing partial group',
      lambda: strict(lambda: mi.grouper(iter('abcde'), 2, incomplete='strict')))
check('reshape', 'Reshape still respects nested dimensions',
      lambda: [list(row) for row in mi.reshape(range(6), (2, 3))] == [[0, 1, 2], [3, 4, 5]])
print(json.dumps(dict(schema_version=1, checks=checks)))
