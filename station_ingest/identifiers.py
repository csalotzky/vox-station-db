"""Country identifiers for 16-bit radio keys. A digit alone is never a country."""
from collections import defaultdict

ETSI = "https://www.etsi.org/deliver/etsi_ts/101700_101799/101756/02.01.01_60/ts_101756v020101p.pdf"
STANDARD = {"url": ETSI + "#page=10", "retrieved_on": "2026-12-30"}

# ETSI TS 101 756 V2.1.1 tables 3, 6, 7 (European area and other
# supported markets). FM Americas use IEC 62106-4 Table 2, including
# Brazil's additional digits: https://webstore.ansi.org/preview-pages/DS/preview_M316757CURES.pdf#page=15
# Each entry is an ISO alpha-2 code followed by its allocated hex digits.
ALLOCATIONS = {
    0xE0: "AL9 DZ2 AD3 ATA BE6 EGF DE1D HUB IL4 IT5 MTC RU7",
    0xE1: "BG8 CY2 DK9 FI6 FRF GIA GR1 IQB JO5 LYD LU7 ROE SM3 CH4 GBC",
    0xE2: "CZ2 ISA LI9 LTC MCB MA1 NOF PL3 RSD SK5 ESE SY6 TN7 VA4",
    0xE3: "AZB BYF HRC IE2 KZD LV9 LBA ME1 NL8 SEE TJ5 TR3",
    0xE4: "AMA BAF EE2 GEC XK7 KG3 MK3 MD1 PT8 SI9 TME UA6 UZB",
    0xA0: "US123456789ABDE", 0xA1: "CABCDE", 0xA2: "BR3BCD",
    0xF0: "AU12345678", 0xF3: "TH2",
}
KEYS = defaultdict(set)
for ecc, entries in ALLOCATIONS.items():
    for item in entries.split():
        for digit in item[2:]:
            KEYS[ecc, int(digit, 16)].add(item[:2])


def country_for(code, ecc):
    if not isinstance(code, int) or not 0 < code <= 65535:
        return None
    countries = KEYS.get((ecc, code >> 12), ())
    return next(iter(countries)) if len(countries) == 1 else None


def derive_ecc(code, country):
    if not isinstance(code, int) or not 0 < code <= 65535:
        return None
    values = [ecc for (ecc, digit), countries in KEYS.items()
              if code >> 12 == digit and country in countries]
    return values[0] if len(values) == 1 else None
