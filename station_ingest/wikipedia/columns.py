"""Map table column headers to fields with the per-language dictionary.

Matching order: exact after normalization, then the regular-expression entries, then token
containment. A header that matches two fields at the same level is flagged ``ambiguous_header`` and
mapped to nothing; the parser never guesses.
"""

from collections import defaultdict
from dataclasses import dataclass, field
import re

from ..normalization import name_key
from .values import HEADER_UNIT, header_unit


@dataclass
class ColumnSpec:
    index: int
    header: str
    field: str | None = None
    unit: str | None = None
    method: str | None = None  # exact, regex, containment or override
    candidates: tuple = ()  # the fields of an ambiguous header


@dataclass
class ColumnMap:
    columns: list
    flags: list = field(default_factory=list)

    def get(self, name):
        return next((column for column in self.columns if column.field == name), None)

    @property
    def fields(self):
        return {column.field for column in self.columns if column.field}

    @property
    def unrecognised(self):
        return [column for column in self.columns if column.field is None and column.header]


def normalize_header(text):
    """Return ``(label, unit)``: the diacritic-free lower-case words and the unit named in the header."""
    unit = header_unit(text)
    stripped = HEADER_UNIT.sub(" ", text)
    stripped = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", stripped).replace(">", " ")
    return name_key(stripped), unit


class Dictionary:
    def __init__(self, language):
        self.exact = defaultdict(set)
        self.contains = []
        self.regex = []
        for name, entries in language.columns.items():
            for entry in entries:
                label, _ = normalize_header(entry)
                if label:
                    self.exact[label].add(name)
                    self.contains.append((frozenset(label.split()), name))
        for name, patterns in language.regex_columns.items():
            self.regex.extend((pattern, name) for pattern in patterns)

    def lookup(self, label):
        """Return ``(fields, method)``; several fields mean an ambiguous header."""
        found = self.exact.get(label, set())
        if found:
            return self._pick(found), "exact"
        found = {name for pattern, name in self.regex if pattern.search(label)}
        if found:
            return self._pick(found), "regex"
        tokens = set(label.split())
        found = {name for entry, name in self.contains if entry <= tokens}
        if found:
            return self._pick(found), "containment"
        return set(), None

    @staticmethod
    def _pick(found):
        # "ignore" words never compete with a real field in the same header.
        return found - {"ignore"} or found


def duplicate_keys(language):
    """Normalized header words listed under more than one field of a language (must be empty)."""
    seen = defaultdict(set)
    for name, entries in language.columns.items():
        for entry in entries:
            label, _ = normalize_header(entry)
            seen[label].add(name)
    return {label: sorted(fields) for label, fields in seen.items() if len(fields) > 1}


def map_columns(table, language, override_columns=None):
    """Map every column of ``table`` to a field; ``override_columns`` maps 1-based numbers to fields."""
    dictionary = Dictionary(language)
    overrides = override_columns or {}
    columns, flags = [], []
    for index, header in enumerate(table.column_headers):
        label, unit = normalize_header(header)
        spec = ColumnSpec(index, header, unit=unit)
        if str(index + 1) in overrides:
            spec.field, spec.method = overrides[str(index + 1)], "override"
        elif label:
            fields, method = dictionary.lookup(label)
            if len(fields) == 1:
                spec.field, spec.method = next(iter(fields)), method
            elif fields:
                spec.candidates = tuple(sorted(fields))
                flags.append(f"ambiguous_header:{header}")
        columns.append(spec)
    for name in {column.field for column in columns} - {None, "ignore"}:
        same = [column for column in columns if column.field == name]
        if len(same) > 1:
            flags.append(f"duplicate_column:{name}")
            for column in same:
                column.candidates, column.field, column.method = (name,), None, None
    return ColumnMap(columns, flags)
