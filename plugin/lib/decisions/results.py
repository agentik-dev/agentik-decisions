"""The result reader of format 2 (design d44, section 6): what one run of a repo's runner
reported, read from its Cucumber JSON report, the one format godog, Cucumber.js and
pytest-bdd all write. The tool never runs a test; a report is an optional input.

    read_cucumber_json(text) -> [Result]
"""

import json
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
