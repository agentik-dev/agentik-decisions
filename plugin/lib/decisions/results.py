"""The result reader of format 2 (design d44, section 6): what one run of a repo's runner
reported, read from its Cucumber JSON report, the one format godog, Cucumber.js and
pytest-bdd all write. The tool never runs a test; a report is an optional input.

    read_cucumber_json(text) -> [Result]
    status(test, results, root) -> 'passed' | 'failed' | 'not run' | 'other'
"""

import json
import os
from typing import NamedTuple

FAILED = ("failed", "ambiguous")


class Result(NamedTuple):
    """One reported scenario or outline row: the feature's `uri`, the element's `line`,
    and `status`, one of `passed`, `failed` or `other`."""

    uri: str
    line: int
    status: str


class Unreadable(ValueError):
    """A report that is not an array of features; its text is one sentence."""


def _where(text):
    """(path, line) of a `path:line` location, else (None, None)."""
    if isinstance(text, str) and ":" in text:
        path, _, line = text.rpartition(":")
        if path and line.isdigit():
            return path, int(line)
    return None, None


def _objects(holder, key, where):
    """The list `holder[key]` of objects, empty when absent or null; Unreadable otherwise."""
    value = holder.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        raise Unreadable("The `%s` value of %s is not an array." % (key, where))
    for index, one in enumerate(value, 1):
        if not isinstance(one, dict):
            raise Unreadable("Entry %d of `%s` in %s is not an object." % (index, key, where))
    return value


def _statuses(element, where):
    """The status of each step and each before or after hook of one element, a step's own
    hooks included, lower case, None where a result or status is absent; (statuses, whether
    it has a step)."""
    steps = _objects(element, "steps", where)
    entries = steps + _objects(element, "before", where) + _objects(element, "after", where)
    for index, one in enumerate(steps, 1):
        inner = "step %d of %s" % (index, where)
        entries += _objects(one, "before", inner) + _objects(one, "after", inner)
    found = []
    for one in entries:
        result = one.get("result")
        if result is None:
            found.append(None)
            continue
        if not isinstance(result, dict):
            raise Unreadable("A result in %s is not an object." % where)
        status = result.get("status")
        if status is not None and not isinstance(status, str):
            raise Unreadable("A status in %s is not a string." % where)
        found.append(status.lower() if status is not None else None)
    return found, bool(steps)


def _status(found, has_step):
    """`failed`, `passed` or `other` for one element's statuses."""
    if any(one in FAILED for one in found):
        return "failed"
    if has_step and all(one == "passed" for one in found):
        return "passed"
    return "other"


def read_cucumber_json(text):
    """The results of a Cucumber JSON report, in its order. A background element is no
    result; one with a failed or ambiguous step or hook fails the next element of its
    feature that is not a background. Any shape the reader does not expect is Unreadable."""
    try:
        features = json.loads(text)
    except (ValueError, RecursionError):
        raise Unreadable("The report is not JSON this reader can parse.")
    if not isinstance(features, list):
        raise Unreadable("The report's top is not an array of features.")
    found = []
    for at, feature in enumerate(features, 1):
        if not isinstance(feature, dict):
            raise Unreadable("Feature %d of the report is not an object." % at)
        uri = feature.get("uri")
        if uri is not None and not isinstance(uri, str):
            raise Unreadable("The uri of feature %d is not a string." % at)
        doomed = False
        for index, element in enumerate(_objects(feature, "elements", "feature %d" % at), 1):
            where = "element %d of feature %d" % (index, at)
            statuses, has_step = _statuses(element, where)
            if element.get("type") == "background":
                doomed = doomed or any(one in FAILED for one in statuses)
                continue
            path, line = _where(element.get("location"))
            line = line if element.get("line") is None else element.get("line")
            if not (uri or path) or not isinstance(line, int) or isinstance(line, bool):
                raise Unreadable("Element %d of feature %d names no uri and line, and no "
                                 "location of the form path:line." % (index, at))
            status = "failed" if doomed else _status(statuses, has_step)
            found.append(Result(uri or path, line, status))
            doomed = False
    return found


def _against(root, path):
    """`path` read against `root`: an absolute path stays, links and `.` resolved."""
    return os.path.realpath(os.path.join(root, path))


def status(test, results, root):
    """`passed`, `failed`, `not run` or `other` for one `gherkin.Test`. A result counts when
    its uri, read against `root`, is the test's path (read against `root` too). A plain
    scenario takes the results at its line; a table those at its row lines, or, with none
    there, those at its outline's line, which every table of that outline then shares."""
    path = _against(root, test.path)
    mine = [one for one in results if _against(root, one.uri) == path]
    if test.outline is None:
        found, rows = [one for one in mine if one.line == test.line], ()
    else:
        found = [one for one in mine if one.line in test.rows]
        rows = test.rows
        if not found:
            found, rows = [one for one in mine if one.line == test.outline], ()
    if any(one.status == "failed" for one in found):
        return "failed"
    if not found:
        return "not run"
    covered = set(one.line for one in found)
    if all(one.status == "passed" for one in found) and all(row in covered for row in rows):
        return "passed"
    return "other"
