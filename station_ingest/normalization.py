"""Shared text and FM frequency normalization."""

from decimal import Decimal
import re
import unicodedata


def name_key(text):
    letters = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(
        letter for letter in letters if not unicodedata.combining(letter)
    )))


def frequency_hz(mhz):
    hz = Decimal(mhz.replace(",", ".")) * 1_000_000
    if hz != hz.to_integral_value() or not 87_500_000 <= hz <= 108_000_000:
        raise ValueError(f"Invalid FM frequency: {mhz}")
    return int(hz)
