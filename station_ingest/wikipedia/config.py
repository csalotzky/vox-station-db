"""Load and validate the JSON configuration of the Wikipedia parser; unknown keys are errors."""

from dataclasses import dataclass, field
import json
from pathlib import Path
import re


COLUMN_FIELDS = (
    "frequency_hz", "programme", "pi", "pi_switched", "rds_ps", "erp_w", "erp_max_w", "polarization",
    "antenna_height_agl_m", "region", "sid", "eid", "ensemble", "dab_channel", "status", "end_date",
    "elsewhere", "ignore",
)
TABLE_WORD_KINDS = ("other_site", "dab", "tv", "am")
POLARIZATIONS = ("horizontal", "vertical", "mixed", "circular")
ROLES = ("skip", "fill_rows", "fill_fields", "primary")
STATUSES = ("active", "former", "unknown")


@dataclass
class Language:
    language: str
    columns: dict
    regex_columns: dict
    no_value: tuple
    polarization: dict
    status_former_words: tuple
    status_active_words: tuple
    row_former_patterns: tuple
    row_planned_patterns: tuple
    pi_switched_words: tuple
    table_words: dict
    site_title_prefixes: tuple
    comment: str = ""


@dataclass
class Category:
    lang: str
    title: str
    depth: int = 1
    exclude_title_patterns: tuple = ()


@dataclass
class Country:
    country_code: str
    role: str
    categories: list
    ecc: dict = field(default_factory=dict)
    overrides: dict = field(default_factory=dict)
    comment: str = ""
    streams: dict = None
    neighbours: list = field(default_factory=list)


def read_json(path):
    path = Path(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {path}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def check_keys(where, value, required, optional=()):
    unknown = set(value) - set(required) - set(optional)
    if unknown:
        raise ValueError(f"{where}: unknown keys {sorted(unknown)}")
    missing = set(required) - set(value)
    if missing:
        raise ValueError(f"{where}: missing keys {sorted(missing)}")


def check_list(where, value, item_type=str):
    if not isinstance(value, list) or not all(isinstance(item, item_type) for item in value):
        raise ValueError(f"{where}: expected a list of {item_type.__name__}")
    return tuple(value)


def check_patterns(where, value):
    patterns = check_list(where, value)
    compiled = []
    for pattern in patterns:
        try:
            compiled.append(re.compile(pattern, re.IGNORECASE))
        except re.error as error:
            raise ValueError(f"{where}: invalid regular expression {pattern!r}: {error}") from error
    return tuple(compiled)


def parse_language(value, where="language"):
    check_keys(where, value, ("language", "columns", "polarization"), (
        "comment", "regex_columns", "no_value", "status_former_words", "status_active_words",
        "row_former_patterns", "row_planned_patterns", "pi_switched_words", "table_words", "site_title_prefixes"))
    if not isinstance(value["language"], str) or not re.fullmatch(r"[a-z]{2,3}", value["language"]):
        raise ValueError(f"{where}: invalid language code")
    columns = value["columns"]
    if not isinstance(columns, dict):
        raise ValueError(f"{where}: columns must be an object")
    unknown = set(columns) - set(COLUMN_FIELDS)
    if unknown:
        raise ValueError(f"{where}: unknown column fields {sorted(unknown)}")
    columns = {name: check_list(f"{where}.columns.{name}", words) for name, words in columns.items()}
    regex_columns = value.get("regex_columns", {})
    if not isinstance(regex_columns, dict) or set(regex_columns) - set(COLUMN_FIELDS):
        raise ValueError(f"{where}: regex_columns must map known fields to pattern lists")
    regex_columns = {name: check_patterns(f"{where}.regex_columns.{name}", patterns)
                     for name, patterns in regex_columns.items()}
    polarization = value["polarization"]
    if not isinstance(polarization, dict) or not set(polarization.values()) <= set(POLARIZATIONS):
        raise ValueError(f"{where}: polarization values must be one of {POLARIZATIONS}")
    table_words = value.get("table_words", {})
    if not isinstance(table_words, dict) or set(table_words) - set(TABLE_WORD_KINDS):
        raise ValueError(f"{where}: table_words keys must be among {TABLE_WORD_KINDS}")
    return Language(
        language=value["language"], columns=columns, regex_columns=regex_columns,
        no_value=check_list(f"{where}.no_value", value.get("no_value", [])),
        polarization={str(key): item for key, item in polarization.items()},
        status_former_words=check_list(f"{where}.status_former_words", value.get("status_former_words", [])),
        status_active_words=check_list(f"{where}.status_active_words", value.get("status_active_words", [])),
        row_former_patterns=check_patterns(f"{where}.row_former_patterns", value.get("row_former_patterns", [])),
        row_planned_patterns=check_patterns(f"{where}.row_planned_patterns", value.get("row_planned_patterns", [])),
        pi_switched_words=check_list(f"{where}.pi_switched_words", value.get("pi_switched_words", [])),
        table_words={kind: check_list(f"{where}.table_words.{kind}", words) for kind, words in table_words.items()},
        site_title_prefixes=check_list(f"{where}.site_title_prefixes", value.get("site_title_prefixes", [])),
        comment=value.get("comment", ""),
    )


def load_language(path):
    return parse_language(read_json(path), str(path))


def parse_override(where, value):
    check_keys(where, value, (), ("status", "columns", "skip"))
    if "status" in value and value["status"] not in STATUSES:
        raise ValueError(f"{where}: status must be one of {STATUSES}")
    columns = value.get("columns", {})
    if not isinstance(columns, dict):
        raise ValueError(f"{where}: columns must be an object")
    for index, name in columns.items():
        if not index.isdigit() or int(index) < 1 or name not in COLUMN_FIELDS:
            raise ValueError(f"{where}: columns maps a 1-based column number to one of {COLUMN_FIELDS}")
    if "skip" in value and not isinstance(value["skip"], bool):
        raise ValueError(f"{where}: skip must be true or false")
    return value


def parse_country(value, where="country"):
    check_keys(where, value, ("country_code", "role", "categories"), ("comment", "ecc", "overrides", "streams", "neighbours"))
    if not isinstance(value["country_code"], str) or not re.fullmatch(r"[A-Z]{2}", value["country_code"]):
        raise ValueError(f"{where}: country_code must be an ISO 3166-1 alpha-2 code")
    if value["role"] not in ROLES:
        raise ValueError(f"{where}: role must be one of {ROLES}")
    categories = []
    if not isinstance(value["categories"], list):
        raise ValueError(f"{where}: categories must be a list")
    for number, item in enumerate(value["categories"], 1):
        label = f"{where}.categories[{number}]"
        if not isinstance(item, dict):
            raise ValueError(f"{label}: expected an object")
        check_keys(label, item, ("lang", "title"), ("depth", "exclude_title_patterns"))
        depth = item.get("depth", 1)
        if not isinstance(item["lang"], str) or not isinstance(item["title"], str) or not isinstance(depth, int) \
                or isinstance(depth, bool) or depth < 0:
            raise ValueError(f"{label}: lang and title are text and depth is a non-negative integer")
        check_patterns(f"{label}.exclude_title_patterns", item.get("exclude_title_patterns", []))
        categories.append(Category(item["lang"], item["title"], depth,
                                   tuple(item.get("exclude_title_patterns", []))))
    ecc = value.get("ecc", {})
    if ecc:
        check_keys(f"{where}.ecc", ecc, ("pi_prefix", "value", "url", "locator"), ("retrieved_on",))
        if not re.fullmatch(r"[0-9A-Fa-f]+", ecc["pi_prefix"]) or not re.fullmatch(r"[0-9A-Fa-f]{2}", ecc["value"]):
            raise ValueError(f"{where}.ecc: pi_prefix is one or more hexadecimal digits (every one maps to the ECC) and value two")
    neighbours = value.get("neighbours", [])
    if not isinstance(neighbours, list) or (neighbours and not ecc):
        raise ValueError(f"{where}: neighbours is a list and needs the country's own ecc")
    for number, neighbour in enumerate(neighbours, 1):
        label = f"{where}.neighbours[{number}]"
        check_keys(label, neighbour, ("country", "pi_prefix", "value", "url", "locator"), ("retrieved_on",))
        if not re.fullmatch(r"[0-9A-Fa-f]+", neighbour["pi_prefix"]) or not re.fullmatch(r"[0-9A-Fa-f]{2}", neighbour["value"]):
            raise ValueError(f"{label}: pi_prefix is hexadecimal digits and value two")
        if set(neighbour["pi_prefix"].upper()) & set(ecc["pi_prefix"].upper()):
            raise ValueError(f"{label}: a digit of the country's own ecc cannot belong to a neighbour")
    overrides = value.get("overrides", {})
    if not isinstance(overrides, dict):
        raise ValueError(f"{where}: overrides must be an object")
    for page, tables in overrides.items():
        if not re.fullmatch(r"[a-z]{2,3}:.+", page) or not isinstance(tables, dict):
            raise ValueError(f"{where}.overrides: keys look like 'de:Sender Wavre'")
        for table, override in tables.items():
            if not re.fullmatch(r"table_\d+", table) or not isinstance(override, dict):
                raise ValueError(f"{where}.overrides[{page!r}]: keys look like 'table_3'")
            parse_override(f"{where}.overrides[{page!r}][{table!r}]", override)
    streams = value.get("streams")
    if streams is not None:
        if not isinstance(streams, dict):
            raise ValueError(f"{where}: streams must be an object")
        check_keys(f"{where}.streams", streams, (), ("relaxed_name", "shared_pi", "programme_aliases"))
        aliases = streams.get("programme_aliases", {})
        if not isinstance(aliases, dict):
            raise ValueError(f"{where}.streams.programme_aliases must be an object")
        for name, labels in aliases.items():
            check_list(f"{where}.streams.programme_aliases[{name!r}]", labels)
        shared = streams.get("shared_pi")
        if shared is not None:
            if not isinstance(shared, dict):
                raise ValueError(f"{where}.streams.shared_pi must be an object")
            check_keys(f"{where}.streams.shared_pi", shared, ("generic_words",))
            check_list(f"{where}.streams.shared_pi.generic_words", shared["generic_words"])
        relaxed = streams.get("relaxed_name")
        if relaxed is not None:
            if not isinstance(relaxed, dict):
                raise ValueError(f"{where}.streams.relaxed_name must be an object")
            check_keys(f"{where}.streams.relaxed_name", relaxed, ("generic_words", "state_names"))
            check_list(f"{where}.streams.relaxed_name.generic_words", relaxed["generic_words"])
            check_list(f"{where}.streams.relaxed_name.state_names", relaxed["state_names"])
    return Country(value["country_code"], value["role"], categories, ecc, overrides, value.get("comment", ""),
                   streams, neighbours)


def load_country(path):
    return parse_country(read_json(path), str(path))


@dataclass
class Settings:
    min_interval_seconds: float
    maxlag: int
    user_agent: str
    batch_size: int
    max_retries: int
    timeout_seconds: float
    cache_dir: str
    default_depth: int


def parse_settings(value, where="settings"):
    check_keys(where, value, ("api", "cache_dir", "default_depth"), ("comment",))
    api = value["api"]
    if not isinstance(api, dict):
        raise ValueError(f"{where}: api must be an object")
    check_keys(f"{where}.api", api, ("min_interval_seconds", "maxlag", "user_agent", "batch_size", "max_retries",
                                      "timeout_seconds"))
    numbers = {name: api[name] for name in ("min_interval_seconds", "timeout_seconds")}
    integers = {name: api[name] for name in ("maxlag", "batch_size", "max_retries")}
    if any(isinstance(item, bool) or not isinstance(item, (int, float)) or item <= 0 for item in numbers.values()):
        raise ValueError(f"{where}.api: intervals and timeouts are positive numbers")
    if any(isinstance(item, bool) or not isinstance(item, int) or item < 1 for item in integers.values()):
        raise ValueError(f"{where}.api: maxlag, batch_size and max_retries are positive integers")
    if api["batch_size"] > 50:
        raise ValueError(f"{where}.api: batch_size is at most 50 titles per query")
    if not isinstance(api["user_agent"], str) or not api["user_agent"].strip():
        raise ValueError(f"{where}.api: user_agent is required")
    if not isinstance(value["cache_dir"], str) or not value["cache_dir"]:
        raise ValueError(f"{where}: cache_dir is required")
    depth = value["default_depth"]
    if isinstance(depth, bool) or not isinstance(depth, int) or depth < 0:
        raise ValueError(f"{where}: default_depth is a non-negative integer")
    return Settings(float(api["min_interval_seconds"]), api["maxlag"], api["user_agent"], api["batch_size"],
                    api["max_retries"], float(api["timeout_seconds"]), value["cache_dir"], depth)


def load_settings(path):
    return parse_settings(read_json(path), str(path))
