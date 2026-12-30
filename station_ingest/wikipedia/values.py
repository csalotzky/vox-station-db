"""Layer 3 value parsers: pure functions that turn cell text into typed values.

Every function reads text from one cell of a column that was mapped to the matching field. None of
them looks at free text elsewhere, so a PI or an SId is never guessed from a programme name.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re

from ..normalization import frequency_hz, name_key


DASHES = set("-\u2010\u2011\u2012\u2013\u2014\u2015\u2212?\u00b7 \t")
FREQUENCY = re.compile(
    r"(?<!\d)(?P<number>\d{2,3}[.,]\d{1,3})(?!\d)(?:\s*(?P<unit>[kM]Hz))?"
    r"|(?<![\d.,])(?P<whole>\d{2,3})\s*(?P<whole_unit>MHz)\b"
    r"|(?<![\d.,])(?P<khz>\d{4,6})\s*(?P<khz_unit>kHz)\b",
    re.IGNORECASE)
HEADER_UNIT = re.compile(r"(?:[(\[]\s*(?:in\s+)?|\bin\s+)(?P<unit>MHz|kHz|dBW|kW|W)\s*[)\]]?(?![\w])", re.IGNORECASE)
PI_EXACT = re.compile(r"(?<![0-9A-Za-z])[0-9A-Fa-f]{4}(?![0-9A-Za-z])")
PI_PATTERN = re.compile(r"(?<![0-9A-Za-z*?])(?=[0-9A-Fa-fvVxX*?]*\d)(?=[0-9A-Fa-f]*[vVxX*?])[0-9A-Fa-fvVxX*?]{3,6}(?![0-9A-Za-z*?])")
SID_HEX = re.compile(r"(?<![0-9A-Za-z])(?:0x)?([0-9A-Fa-f]{4}|[0-9A-Fa-f]{8})(?![0-9A-Za-z])")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
PS_NOTE = re.compile(r"\s*\((?:RDS[- ]?)?PS\s*:[^)]*\)\s*$", re.IGNORECASE)
POLARIZATIONS = {"horizontal", "vertical", "mixed", "circular"}


def is_no_value(text, tokens=()):
    """True for empty cells, dash-only cells and the language's "unknown" tokens (k. A., n/a)."""
    stripped = text.strip()
    if not stripped or all(char in DASHES for char in stripped):
        return True
    key = re.sub(r"[\s.]", "", stripped.casefold().lstrip("\u2014\u2013-\u2212 "))
    return key in {re.sub(r"[\s.]", "", token.casefold().lstrip("\u2014\u2013-\u2212 ")) for token in tokens}


def header_unit(label):
    """Unit named in a column header such as ``ERP (kW)``, ``Frequenz [MHz]`` or ``ERP in kW``."""
    match = HEADER_UNIT.search(label)
    return match.group("unit") if match else None


def _mhz(number, unit):
    value = Decimal(number.replace(",", "."))
    return value / 1000 if unit and unit.lower() == "khz" else value


def parse_mhz(text, unit="MHz", sort_value=None):
    """Every frequency of a cell in MHz, whatever the band; used by the classifier and by FM parsing.

    A ``data-sort-value`` that is a plain number wins over the visible text. Decimal commas are not
    list separators: ``98,5 / 101,3`` holds two frequencies.
    """
    if sort_value:
        try:
            return [_mhz(sort_value.strip(), unit)]
        except InvalidOperation:
            pass
    values = []
    for match in FREQUENCY.finditer(text):
        number = match.group("number") or match.group("whole") or match.group("khz")
        cell_unit = match.group("unit") or match.group("whole_unit") or match.group("khz_unit") or unit
        value = _mhz(number, cell_unit)
        if value not in values:
            values.append(value)
    return values


def parse_frequencies(text, unit="MHz", sort_value=None):
    """Return ``(frequencies_hz, problems)`` for an FM frequency cell.

    A value outside 87.5-108.0 MHz or off the shared normalization grid is reported as a problem
    and left out of the result.
    """
    values, problems = [], []
    for mhz in parse_mhz(text, unit, sort_value):
        try:
            hz = frequency_hz(format(mhz, "f"))
        except (ValueError, InvalidOperation):
            problems.append(f"frequency_out_of_range:{format(mhz, 'f')}")
            continue
        if hz not in values:
            values.append(hz)
    return values, problems


@dataclass(frozen=True)
class PiToken:
    value: str
    kind: str  # "exact" or "pattern"
    role: str | None = None  # "switched" when the cell says so
    text: str = ""


def parse_pi(text, switched_words=()):
    """Return ``(tokens, problems)`` for a cell of a column mapped to a PI field.

    Exact PIs are four hexadecimal digits with at least one digit (so ordinary words never count);
    ``0000`` is rejected. Wildcard forms such as ``D3xx`` or ``A9v3FF`` are patterns, not codes.
    A token followed by a switched word such as ``(regional)`` is marked ``switched``.
    """
    tokens, problems = [], []
    found = []
    for match in PI_PATTERN.finditer(text):
        found.append((match.start(), match.end(), "pattern", match.group(0)))
    for match in PI_EXACT.finditer(text):
        token = match.group(0)
        if not any(token_start <= match.start() < token_end for token_start, token_end, _, _ in found):
            if not any(char.isdigit() for char in token):
                problems.append(f"pi_not_a_code:{token}")
            elif int(token, 16) == 0:
                problems.append("pi_zero")
            else:
                found.append((match.start(), match.end(), "exact", token))
    found.sort()
    keys = [name_key(word) for word in switched_words]
    for index, (_, end, kind, token) in enumerate(found):
        following = text[end: found[index + 1][0] if index + 1 < len(found) else len(text)]
        following_key = name_key(following)
        role = "switched" if any(key and re.search(rf"\b{re.escape(key)}", following_key) for key in keys) else None
        tokens.append(PiToken(token.upper() if kind == "exact" else token.replace("X", "x").replace("V", "v"),
                              kind, role, text=token))
    return tokens, problems


@dataclass(frozen=True)
class Erp:
    watts: float | None
    qualifier: str | None = None  # "<", ">" or "~" when the cell does not give an exact value


def parse_erp(text, unit="kW", no_value=()):
    """Return ``(Erp, problem)``; the unit of the cell wins over the column unit."""
    if is_no_value(text, no_value):
        return Erp(None), None
    numbers = list(NUMBER.finditer(text))
    if len(numbers) != 1:
        return Erp(None), "erp_ambiguous" if numbers else "erp_unparsed"
    match = numbers[0]
    value = float(match.group(0).replace(",", "."))
    cell_unit = re.match(r"\s*(dBW|dbw|kW|KW|kw|mW|MW|W|w)\b", text[match.end():])
    unit = {"dBW": "dbw", "dbw": "dbw", "kW": "kw", "KW": "kw", "kw": "kw", "mW": "mw", "MW": "MW", "W": "w", "w": "w"}[
        cell_unit.group(1)] if cell_unit else (unit or "kW").lower()
    if unit == "dbw":
        watts = 10 ** (value / 10)
    elif unit == "kw":
        watts = value * 1000
    elif unit == "MW":
        watts = value * 1_000_000
    elif unit == "mw":
        watts = value / 1000
    else:
        watts = value
    head = text[:match.start()].strip().lower().rstrip(". ")
    qualifier = next((mark for mark, words in (("<", ("<", "<=", "\u2264", "unter", "under", "max", "bis")),
                                               (">", (">", ">=", "\u2265", "ueber", "over", "min", "ab")),
                                               ("~", ("~", "\u2248", "ca", "circa", "etwa", "approx")))
                      if head.endswith(words)), None)
    return Erp(round(watts, 6), qualifier), None


def parse_polarization(text, mapping, no_value=()):
    """Return ``(value, problem)``; ``mapping`` is the language's table of normalized keys."""
    if is_no_value(text, no_value):
        return None, None
    key = re.sub(r"[\s.]", "", text.casefold())
    value = mapping.get(key)
    if value in POLARIZATIONS:
        return value, None
    return None, f"polarization_unknown:{text.strip()}"


def parse_number(text, no_value=()):
    """A plain number such as an antenna height in metres; ``(value, problem)``."""
    if is_no_value(text, no_value):
        return None, None
    numbers = list(NUMBER.finditer(text))
    if len(numbers) != 1:
        return None, "number_ambiguous"
    return float(numbers[0].group(0).replace(",", ".")), None


def clean_name(text):
    """Programme or site name: footnote marks are already gone; drop a trailing ``(PS: ...)`` note."""
    return " ".join(PS_NOTE.sub("", text).split())


def clean_ps(text):
    """RDS PS as Wikipedia writes it: underscores stand for the padding spaces."""
    return " ".join(text.replace("_", " ").split())


def parse_sid(text):
    """Return ``(sid, kind, problem)``: ``audio`` for 16 bits, ``data`` for 32 bits, else ``(None, None, problem)``."""
    matches = list(SID_HEX.finditer(text))
    if len(matches) != 1:
        return None, None, "sid_ambiguous" if matches else "sid_unparsed"
    digits = matches[0].group(1)
    value = int(digits, 16)
    if value == 0:
        return None, None, "sid_zero"
    if len(digits) == 4:
        return value, "audio", None
    return (value, "data", None) if value > 0xFFFF else (None, None, "sid_data_too_small")


def parse_eid(text):
    """Return ``(eid, problem)`` for four hexadecimal digits."""
    matches = list(re.finditer(r"(?<![0-9A-Za-z])(?:0x)?([0-9A-Fa-f]{4})(?![0-9A-Za-z])", text))
    if len(matches) != 1:
        return None, "eid_ambiguous" if matches else "eid_unparsed"
    value = int(matches[0].group(1), 16)
    return (value, None) if value else (None, "eid_zero")


def dab_channel(text):
    """DAB channel label such as ``11D`` from a block cell, else ``None``."""
    match = re.search(r"(?<![0-9A-Za-z])((?:[5-9]|1[0-3])[A-F]|D\d)(?![0-9A-Za-z])", text)
    return match.group(1) if match else None
