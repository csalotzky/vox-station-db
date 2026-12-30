"""Exact PIs from a register expression that lists two alternatives for the second nibble."""

import re

PATTERN_NOTE = ("derived from RTR pattern; rule inferred, cross-checked on 4 transmitters against Wikipedia, "
                "not documented by RTR")


def pi_alternatives(raw_pi, prefix=None):
    """PIs of a register expression as ``(code, exact)``.

    A 4-digit hexadecimal code is one exact PI (0000 is no PI). An expression
    ``<c><n1>v<n2><xx>`` lists two PIs, ``<c><n1><xx>`` and ``<c><n2><xx>``: A4v3FF is A4FF and A3FF.
    The pattern reading is not defined by the RTR; it matches the Wikipedia pairs of four Austrian
    transmitters (kronehit A3FF/A4FF, 88.6 AC47/A447, Servus Radio A3E0/AAE0). ``prefix`` restricts the
    first digit (the country digit of the PI); any other shape yields no code.
    """
    text = (raw_pi or "").strip().upper()
    if re.fullmatch(r"[0-9A-F]{4}", text):
        return ((text, True),) if text != "0000" else ()
    first = "[0-9A-F]" if prefix is None else re.escape(prefix.upper())
    if match := re.fullmatch(rf"({first})([0-9A-F])V([0-9A-F])([0-9A-F]{{2}})", text):
        head, one, other, tail = match.groups()
        return tuple((code, False) for code in dict.fromkeys((head + one + tail, head + other + tail)))
    return ()
