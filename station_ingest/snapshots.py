"""Fetch documents and retain raw responses for offline builds."""

from base64 import b64encode
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen


@contextmanager
def temporary_sibling(target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=f".{target.name}.",
                                     delete=False) as handle:
        temporary = Path(handle.name)
    try:
        yield temporary
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def download(url):
    request = Request(url, headers={"User-Agent": "vox-station-db (github.com/csalotzky/vox-station-db)"})
    with urlopen(request, timeout=20) as response:
        body = response.read()
        source = {
            "url": response.url,
            "retrieved_on": datetime.now(timezone.utc).date().isoformat(),
        }
        if body.startswith((b"%PDF-", b"PK\x03\x04", b"\x1f\x8b")):
            source.update(encoding="base64", content=b64encode(body).decode("ascii"))
        else:
            source["content"] = body.decode(response.headers.get_content_charset() or "utf-8-sig")
        return source


def read_snapshot(path, required_sources):
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(snapshot, dict):
        raise ValueError(f"Invalid snapshot at {path}")
    for key in required_sources:
        source = snapshot.get(key)
        if not isinstance(source, dict) or any(
            not isinstance(source.get(field), str) or not source[field]
            for field in ("url", "retrieved_on", "content")
        ):
            raise ValueError(f"{path} lacks a complete {key} response")
    return snapshot


def write_snapshot(path, snapshot):
    with temporary_sibling(path) as temporary:
        temporary.write_text(json.dumps(snapshot, ensure_ascii=False) + "\n", encoding="utf-8")
