"""The Cucumber JSON report (packet d61, design d44 section 6): what each test of one run
gave, read from the file that `godog` (`--godog.format=cucumber`), Cucumber.js
(`--format json`) and `pytest-bdd` (`--cucumberjson`) write.

From a report the module reads only each feature's `uri`, each element's `line` and
`type`, and the `result.status` of its steps and of its `before` and `after` hooks. It
starts no process and writes no file (ADR 4.1).

    read(path) -> [Result]
"""

import json
from typing import NamedTuple

from .common import Refusal

# R1: the largest report read, in bytes; a report may embed screenshots
MAX_BYTES = 32 * 1024 * 1024
# R1: an integer literal longer than this is kept as text, so no key holds a number that
# int() refuses and an over-long `line` reads as no integer
DIGITS = 30


class Result(NamedTuple):
    """R1: one test of a report: the feature's `uri`, the element's `line`, and whether
    each of its steps and hooks passed."""

    uri: str
    line: int
    passed: bool


class _Long(str):
    """An integer literal of more than DIGITS digits, kept as its text."""


def _integer(text):
    return int(text) if len(text) <= DIGITS else _Long(text)


def _passed(entry):
    """Whether the step or hook `entry` holds `result.status` equal to `passed`."""
    result = entry.get("result") if isinstance(entry, dict) else None
    return isinstance(result, dict) and result.get("status") == "passed"


def _load(path):
    """The JSON value of the report at `path`, or a Refusal naming what is wrong."""
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except OSError as exc:
        raise Refusal("trace: %s: unreadable: %s" % (path, exc.strerror or exc))
    if len(raw) > MAX_BYTES:
        raise Refusal("trace: %s: larger than %d bytes, the most a report may hold"
                      % (path, MAX_BYTES))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Refusal("trace: %s: not UTF-8: byte %d" % (path, exc.start + 1))
    try:
        return json.loads(text, parse_int=_integer)
    except RecursionError:
        raise Refusal("trace: %s: nested too deep to read" % path)
    except ValueError as exc:
        raise Refusal("trace: %s: not JSON: %s" % (path, exc))


def _list(element, key, where, path):
    """The list `element[key]`, empty when absent, or a Refusal when it is no list."""
    value = element.get(key, [])
    if not isinstance(value, list):
        raise Refusal("trace: %s: %s holds %s that is no list" % (path, where, key))
    return value


def read(path):
    """R1: the `Result` of each test element of the report at `path`, in its order. A
    `background` element is no test: its steps and hooks count with the next element of
    its feature. A Refusal names the file and what it cannot use."""
    value = _load(path)
    if not isinstance(value, list):
        raise Refusal("trace: %s: the top level is no array of features" % path)
    results = []
    for index, feature in enumerate(value, 1):
        where = "feature %d" % index
        if not isinstance(feature, dict):
            raise Refusal("trace: %s: %s is no object" % (path, where))
        uri, elements = feature.get("uri"), feature.get("elements")
        if not isinstance(uri, str):
            raise Refusal("trace: %s: %s holds no string uri" % (path, where))
        if not isinstance(elements, list):
            raise Refusal("trace: %s: %s holds no list elements" % (path, where))
        carried = []
        for number, element in enumerate(elements, 1):
            here = "%s, element %d" % (where, number)
            if not isinstance(element, dict):
                raise Refusal("trace: %s: %s is no object" % (path, here))
            line = element.get("line")
            if type(line) is not int or line < 1:
                raise Refusal("trace: %s: %s holds a line that is no integer from 1"
                              % (path, here))
            steps = _list(element, "steps", here, path)
            hooks = _list(element, "before", here, path) + _list(element, "after", here,
                                                                 path)
            if element.get("type") == "background":
                carried.append((steps, hooks))
                continue
            steps = [step for own, _ in carried for step in own] + steps
            hooks = [hook for _, own in carried for hook in own] + hooks
            carried = []
            results.append(Result(uri, line, bool(steps)
                                  and all(_passed(entry) for entry in steps + hooks)))
    return results
