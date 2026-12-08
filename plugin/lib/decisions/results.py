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


def _statuses(element):
    """The status of each step and each before or after hook of one element, a step's own
    hooks included; (statuses, whether it has a step)."""
    found, steps = [], element.get("steps") or []
    hooks = list(element.get("before") or []) + list(element.get("after") or [])
    for one in steps:
        if isinstance(one, dict):
            hooks += list(one.get("before") or []) + list(one.get("after") or [])
    for one in list(steps) + hooks:
        result = one.get("result") if isinstance(one, dict) else None
        status = result.get("status") if isinstance(result, dict) else None
        found.append(status.lower() if isinstance(status, str) else None)
    return found, bool(steps)


def _status(element):
    """`failed`, `passed` or `other` for one element of a report."""
    found, has_step = _statuses(element)
    if any(one in FAILED for one in found):
        return "failed"
    if has_step and all(one == "passed" for one in found):
        return "passed"
    return "other"


def read_cucumber_json(text):
    """The results of a Cucumber JSON report, in its order; background elements skipped."""
    try:
        features = json.loads(text)
    except ValueError:
        raise Unreadable("The report is not JSON.")
    if not isinstance(features, list):
        raise Unreadable("The report's top is not an array of features.")
    found = []
    for at, feature in enumerate(features, 1):
        if not isinstance(feature, dict):
            raise Unreadable("Feature %d of the report is not an object." % at)
        elements = feature.get("elements") or []
        if not isinstance(elements, list):
            raise Unreadable("The elements of feature %d are not an array." % at)
        for index, element in enumerate(elements, 1):
            if not isinstance(element, dict):
                raise Unreadable("Element %d of feature %d is not an object." % (index, at))
            if element.get("type") == "background":
                continue
            path, line = _where(element.get("location"))
            uri = feature.get("uri")
            uri = uri if isinstance(uri, str) and uri else path
            line = element.get("line", line)
            if not uri or not isinstance(line, int) or isinstance(line, bool):
                raise Unreadable("Element %d of feature %d names no uri and line, and no "
                                 "location of the form path:line." % (index, at))
            found.append(Result(uri, line, _status(element)))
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
