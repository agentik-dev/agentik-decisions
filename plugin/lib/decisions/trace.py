"""`trace` (packet d60, design d44 section 6): which statements of a format-2 ledger the
`.feature` tests of its repo cite.

A test's tags link it to statements: `@adr-N.K` and `@adr-N` cite, `@reverses-adr-N.K` and
`@reverses-adr-N` name removed statements, `@milestone-M`, `@pending` and `@manual` mark
it. The ledger's front matter may rename each tag and name the folders read. `trace` reads
each test's tags with `gherkin.read_folder` and the log with `adrlog.fold`, prints, and
stores nothing: it writes no file and starts no process (ADRs 4.1 and 4.2).

    cmd_trace(args, path, out, err) -> exit code
"""

import os
import re
from typing import NamedTuple

from . import gherkin
from .common import Refusal, read_text
from .format2 import front_value
from .ledger import display

# R1: the key naming the folders read, and its default
FEATURES = "features"
# R1: (key, role, default name) of each tag
TAG_KEYS = (("tag-adr", "adr", "adr"), ("tag-reverses", "reverses", "reverses-adr"),
            ("tag-milestone", "milestone", "milestone"), ("tag-pending", "pending", "pending"),
            ("tag-manual", "manual", "manual"))
TAG_NAME = re.compile(r"[a-z][a-z0-9-]*\Z")


class Settings(NamedTuple):
    """R1: `folders` [(path, named)] read in order, `named` False for the default alone;
    `tags` {role: tag name}."""

    folders: tuple
    tags: dict


def settings(text, base):
    """R1: the `Settings` of the ledger `text` whose folder is `base`; a Refusal naming the
    key whose value has another form, or both keys that hold one tag name."""
    raw = front_value(text, FEATURES)
    if raw is None:
        folders = ((os.path.join(base, FEATURES), False),)
    else:
        parts = raw.split(", ")
        if not raw or any(not part or part != part.strip() or "," in part
                          or os.path.isabs(part) for part in parts):
            raise Refusal("trace: the key features holds %r; it names one or more folders "
                          "relative to the ledger's folder, separated by a comma and a space"
                          % raw)
        folders = tuple((os.path.join(base, part), True) for part in parts)
    tags, owner = {}, {}
    for key, role, default in TAG_KEYS:
        value = front_value(text, key)
        value = default if value is None else value
        if not TAG_NAME.match(value):
            raise Refusal("trace: the key %s holds %r; a tag name matches [a-z][a-z0-9-]*"
                          % (key, value))
        if value in owner:
            raise Refusal("trace: the keys %s and %s both name the tag %s; each needs its own"
                          % (owner[value], key, value))
        tags[role], owner[value] = value, key
    return Settings(folders, tags)


def read_tests(folders):
    """([gherkin.Test], [problem line]) of `folders`, each a (path, named) pair: a default
    folder that does not exist gives nothing, and a named one a Refusal naming the key."""
    found, problems = [], []
    for folder, named in folders:
        if not os.path.isdir(folder):
            if named:
                raise Refusal("trace: the key features names %s, which is not a folder"
                              % display(folder))
            continue
        tests, faults = gherkin.read_folder(folder)
        found += tests
        problems += faults
    return found, problems


def relative(line, base):
    """`line`, a path or a `path:line: sentence`, with `base/` cut from its start."""
    head = base.rstrip(os.sep) + os.sep
    return line[len(head):] if line.startswith(head) else line


def cmd_trace(args, path, out, err):
    """R3: the statements view of the ledger at `path`; see the module docstring."""
    base = os.path.dirname(os.path.abspath(path))
    found = settings(read_text(path), base)
    _tests, problems = read_tests(found.folders)
    for problem in problems:
        err.write(relative(problem, base) + "\n")
    return 0
