"""d58: the design axes a preferences survey asks about (design d44 section 5, "First capture").

The plugin ships `axes.md` beside this module, so an installed copy carries it as it carries
the package. Its form: the line `# Design axes`, one paragraph, then one part per axis,
`## <n>. <Title>` numbered from 1 with no gap, two or three lines `- <design>`, then one line
`Shows in: <where the choice comes up>`. `parse` gives the axes in order; `problems` gives
each `(line, sentence)` that breaks the form.
"""

import collections
import os
import re

__all__ = ["parse", "problems", "Axis", "SHIPPED", "MOST"]

SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "axes.md")
# R1: the cap on axes, one survey item each
MOST = 12
HEADING = re.compile(r"## +([0-9]+)\. +(\S.*?)\s*\Z")
DESIGN = re.compile(r"- +(\S.*?)\s*\Z")
SHOWS = re.compile(r"Shows in: +(\S.*?)\s*\Z")  # an empty one counts as missing
# R1: a survey item carries no recommended option, so no design is marked as one
RECOMMENDED = re.compile(r"\(recommended\)", re.IGNORECASE)

# An axis: its number and title as written, its designs, its `Shows in:` text or None, and
# the line numbers of its heading and of each design
Axis = collections.namedtuple("Axis", "number title designs shows line design_lines")


def parse(text):
    """[Axis] of `text`, in the file's order. A line before the first heading, or one that is
    no design and no `Shows in:` line, belongs to no axis."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        heading = HEADING.match(line)
        if heading:
            found.append(Axis(int(heading.group(1)), heading.group(2), [], None, number, []))
            continue
        if not found:
            continue
        design, shows = DESIGN.match(line), SHOWS.match(line)
        if design:
            found[-1].designs.append(design.group(1))
            found[-1].design_lines.append(number)
        elif shows and found[-1].shows is None:
            found[-1] = found[-1]._replace(shows=shows.group(1))
    return found


def problems(text):
    """[(line, sentence)] of `text` against R1's form, by line: no axis, more than 12, a
    number out of order, a title used twice, fewer than two or more than three designs, a
    missing `Shows in:` line, a design that holds `(Recommended)`."""
    found = parse(text)
    if not found:
        return [(1, "no axis; each starts with a line `## <n>. <Title>`")]
    said, titles = [], {}
    for index, axis in enumerate(found, 1):
        if index == MOST + 1:
            said.append((axis.line, "axis %d is one more than the %d a file holds"
                         % (index, MOST)))
        if axis.number != index:
            said.append((axis.line, "axis %d is numbered %d; axes are numbered from 1 with no "
                         "gap" % (index, axis.number)))
        title = axis.title.casefold()
        if title in titles:
            said.append((axis.line, "the title %s is used twice; axis %d holds it first"
                         % (axis.title, titles[title])))
        titles.setdefault(title, index)
        if not 2 <= len(axis.designs) <= 3:
            said.append((axis.line, "axis %d has %d design%s; an axis has two or three"
                         % (index, len(axis.designs), "" if len(axis.designs) == 1 else "s")))
        if axis.shows is None:
            said.append((axis.line, "axis %d has no `Shows in:` line" % index))
        said.extend((line, "a design of axis %d holds (Recommended); no design is marked as "
                     "the better one" % index)
                    for design, line in zip(axis.designs, axis.design_lines)
                    if RECOMMENDED.search(design))
    return sorted(said, key=lambda pair: pair[0])
