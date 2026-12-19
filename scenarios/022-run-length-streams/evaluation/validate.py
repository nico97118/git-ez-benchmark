"""Offline behavior checks for the historical iterator merge."""
import json
from pathlib import Path
import re
import sys
import unittest

# A stale image is an infrastructure error, independent of the candidate.
import six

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


def runs():
    source = [[1], [1], [2], [1]]
    encoded = list(mi.run_length.encode(iter(source)))
    return (encoded == [([1], 2), ([2], 1), ([1], 1)]
            and list(mi.run_length.decode(iter(encoded))) == source
            and list(mi.run_length.encode([])) == []
            and list(mi.run_length.decode([('x', 0), ('y', 2)])) == ['y', 'y'])


def counts():
    source = iter([1, 2, 4, 5, 6, 8, 10])
    return (not mi.exactly_n(source, 2, lambda x: x % 2 == 0)
            and list(source) == [8, 10]
            and mi.exactly_n([0, 1, 0, 1], 2)
            and mi.exactly_n([], 0)
            and not mi.exactly_n([True], 2))


def differences():
    values = [5, -2, 0, 7]
    return (list(mi.difference(mi.accumulate(iter(values)))) == values
            and list(mi.difference(iter([3, 6, 24]), lambda a, b: a // b)) == [3, 2, 4]
            and list(mi.difference([])) == [])


def pipeline():
    stream = mi.seekable(mi.run_length.decode(iter([(2, 2), (5, 3), (1, 1)])))
    changes = mi.difference(stream)
    if not mi.exactly_n(changes, 3):
        return False
    stream.seek(0)
    return list(mi.run_length.encode(stream)) == [(2, 2), (5, 3), (1, 1)]


def api_docs():
    text = Path('docs/api.rst').read_text()
    entries = re.findall(r'^\s*\.\.\s+auto(?:class|function)::\s+(?:[\w.]+\.)?(\w+)', text, re.M)
    return {'run_length', 'exactly_n', 'difference'} <= set(entries)


def upstream_tests():
    from more_itertools.tests import test_more
    loader = unittest.TestLoader()
    tests = unittest.TestSuite()
    for case, minimum in [(test_more.RunLengthTest, 2), (test_more.ExactlyNTests, 3),
                          (test_more.DifferenceTest, 5), (test_more.SeekableTest, 4)]:
        suite = loader.loadTestsFromTestCase(case)
        if suite.countTestCases() < minimum:
            return False
        tests.addTests(suite)
    result = unittest.TestResult()
    tests.run(result)
    return result.wasSuccessful() and not result.skipped


check('import', 'The public package imports', load, 'validity')
check('runs', 'Encode consecutive runs and decode one-shot inputs', runs)
check('counts', 'Stop at the first match beyond the requested count', counts)
check('difference', 'Preserve the first item and operand order', differences)
check('pipeline', 'Count changes and replay a decoded stream', pipeline)
check('docs', 'Both branches remain in the API reference', api_docs)
check('tests', 'Keep and pass the affected upstream test suites', upstream_tests)
print(json.dumps(dict(schema_version=1, checks=checks)))
