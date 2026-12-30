"""Pure rules for using Wikipedia next to an official source (roles ``fill_rows`` and ``fill_fields``).

Nothing here touches SQLite. An official value is never overwritten, an unclear match is never merged,
and programme names are not part of the match. ``combine`` applies these decisions to a build.
"""

from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from ..normalization import name_key


MAX_DISTANCE_KM = 2.0
FILL_FIELDS = ("erp_w", "erp_max_w", "polarization", "antenna_height_agl_m", "latitude_deg", "longitude_deg")


@dataclass(frozen=True)
class Official:
    """The part of an official FM transmission the matcher needs."""

    transmission_id: str
    frequency_hz: int
    pi: int | None = None
    site_name: str | None = None
    locality: str | None = None
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    erp_w: float | None = None
    erp_max_w: float | None = None
    polarization: str | None = None
    antenna_height_agl_m: float | None = None


def distance_km(lat1, lon1, lat2, lon2):
    d_lat, d_lon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
    return 12742 * asin(sqrt(a))


def same_site(candidate, official):
    """Coordinates within about 2 km, else the same normalized site or locality name."""
    if None not in (candidate.site_lat, candidate.site_lon, official.latitude_deg, official.longitude_deg):
        return distance_km(candidate.site_lat, candidate.site_lon, official.latitude_deg, official.longitude_deg) <= MAX_DISTANCE_KM
    names = {name_key(name) for name in (official.site_name, official.locality) if name}
    return bool(candidate.site_name) and name_key(candidate.site_name) in names


def match_official(candidate, officials):
    """Return ``(official, reason)``; ``official`` is ``None`` unless exactly one official row matches."""
    found = [official for official in officials
             if official.frequency_hz == candidate.frequency_hz
             and (candidate.pi is None or official.pi is None or official.pi == int(candidate.pi, 16))
             and same_site(candidate, official)]
    if not found:
        return None, "no_match"
    if len(found) > 1:
        return None, "several_matches"
    return found[0], "matched"


def match_by_frequency_and_pi(candidate, officials):
    """The ``fill_rows`` match for official lists without site coordinates: equal frequency and equal PI.

    Returns ``(official, reason)``. ``official`` is set only when exactly one official transmission has the
    candidate's frequency and PI. Reasons: matched, several_matches, no_pi, other_pi (an official row has the
    frequency but another PI or none) and no_match.
    """
    if not candidate.pi:
        return None, "no_pi"
    pi = int(candidate.pi, 16)
    same_frequency = [official for official in officials if official.frequency_hz == candidate.frequency_hz]
    found = [official for official in same_frequency if official.pi == pi]
    if len(found) > 1:
        return None, "several_matches"
    if found:
        return found[0], "matched"
    return None, "other_pi" if same_frequency else "no_match"


def candidate_values(candidate):
    return {"erp_w": candidate.erp_w, "erp_max_w": candidate.erp_max_w, "polarization": candidate.polarization,
            "antenna_height_agl_m": candidate.antenna_height_agl_m,
            "latitude_deg": candidate.site_lat, "longitude_deg": candidate.site_lon}


@dataclass
class FillDecision:
    action: str  # add_row, add_fields, nothing, unmatched
    reason: str
    official: Official | None = None
    fields: dict | None = None
    disagreements: dict | None = None


def decide(role, candidate, officials, *, fill_pi=False):
    """What a Wikipedia candidate may do for a country with an official source.

    ``fill_fields``: a matched candidate supplies only the fields the official row lacks and never
    adds a transmission. A disagreement is reported, never applied; an unclear match is listed.
    ``fill_rows`` (decided 2026-12-30) matches by frequency and PI only, see ``match_by_frequency_and_pi``: a
    unique match enriches the official row like ``fill_fields``, a candidate with a PI and no match is added as a
    new transmission (reason ``other_pi`` when an official row has that frequency with another PI, to review),
    several matches change nothing, and a candidate without a PI never matches and never adds a row.
    With ``fill_pi`` a matched candidate with an exact PI also supplies ``pi`` when the official row has none
    (a country whose official source publishes no PI, such as Denmark); a PI pattern is never used.
    """
    if role not in {"fill_rows", "fill_fields"}:
        raise ValueError(f"{role} does not combine Wikipedia with an official source")
    if role == "fill_rows":
        official, reason = match_by_frequency_and_pi(candidate, officials)
        if official is None:
            return FillDecision("add_row" if reason in {"no_match", "other_pi"} else "unmatched", reason)
    else:
        official, reason = match_official(candidate, officials)
        if reason == "several_matches":
            return FillDecision("unmatched", reason)
        if official is None:
            return FillDecision("unmatched", reason)
    values = candidate_values(candidate)
    disagreements = {name: (getattr(official, name), value) for name, value in values.items()
                     if value is not None and getattr(official, name) is not None
                     and getattr(official, name) != value
                     and (name not in {"latitude_deg", "longitude_deg"} or abs(getattr(official, name) - value) > 0.02)}
    fields = {name: value for name, value in values.items() if value is not None and getattr(official, name) is None}
    if fill_pi and official.pi is None and candidate.pi:
        fields["pi"] = int(candidate.pi, 16)
    return FillDecision("add_fields" if fields else "nothing", reason, official, fields, disagreements)
