#!/usr/bin/env python3
"""Archive publicly accessible Grimoire metadata without loading models or code."""
import argparse
import concurrent.futures
import hashlib
import json
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.utils import EntryNotFoundError, GatedRepoError, HfHubHTTPError

SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
FILE = "reproduce/reproduce.json"

def retry(fn):
    for attempt in range(5):
        try:
            return fn()
        except HfHubHTTPError as exc:
            status = getattr(exc.response, "status_code", None)
            if status not in (429, 500, 502, 503, 504) or attempt == 4:
                raise
            delay = min(60, 2 ** (attempt + 2))
            header = exc.response.headers.get("Retry-After", "")
            if header.isdigit():
                delay = min(120, max(delay, int(header)))
            time.sleep(delay)
        except (TimeoutError, ConnectionError):
            if attempt == 4:
                raise
            time.sleep(2 ** (attempt + 2))

def collect(model, root):
    row = {"model": model.id, "status": "pending", "source": "https://huggingface.co/" + model.id}
    tags = sorted(model.tags or [])
    row["licenses"] = [t[8:] for t in tags if t.startswith("license:")]
    row["tags"] = tags
    if "gguf" in tags:
        row["status"] = "excluded_gguf"
        return row
    if model.gated:
        row["status"] = "excluded_gated"
        return row
    try:
        parts = model.id.split("/")
        if len(parts) != 2 or not all(SAFE.fullmatch(p) for p in parts):
            raise ValueError("Unexpected repository ID")
        revision = model.sha
        if not revision:
            revision = retry(lambda: HfApi(token=False).model_info(model.id, token=False)).sha
        if not revision or not SHA.fullmatch(revision):
            raise ValueError("Missing or invalid source revision")
        row["revision"] = revision
        row["manifest_url"] = f"https://huggingface.co/{model.id}/resolve/{revision}/{FILE}"
        cache = retry(lambda: hf_hub_download(model.id, FILE, revision=revision, token=False))
        raw = Path(cache).read_bytes()
        if len(raw) > 5_000_000:
            raise ValueError("Manifest exceeds archival size limit")
        if not isinstance(json.loads(raw), dict):
            raise ValueError("Manifest is not a JSON object")
        target = root / "huggingface.co" / parts[0] / (parts[1] + "-" + revision + ".json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        row.update(status="saved", path=target.relative_to(root).as_posix(), bytes=len(raw),
                   sha256=hashlib.sha256(raw).hexdigest())
    except GatedRepoError:
        row["status"] = "excluded_gated"
    except EntryNotFoundError:
        row["status"] = "missing_manifest"
    except Exception as exc:
        row.update(status="error", error=type(exc).__name__ + ": " + str(exc)[:500])
    return row

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    # Same discovery tags and GGUF exclusion as the archived upstream collector.
    api = HfApi(token=False)
    models = list(api.list_models(filter=["heretic", "reproducible"], sort="created_at",
                                 expand=["gated", "tags", "sha"], token=False))
    unique = {model.id: model for model in models}
    if not unique:
        raise RuntimeError("Discovery returned no models; refusing an empty snapshot")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda model: collect(model, root), unique.values()))
    rows.sort(key=lambda row: row["model"])
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    index = {"schema": 1, "source": "https://huggingface.co/spaces/heretic-org/Heretic-Grimoire",
             "filter": ["heretic", "reproducible"], "started_utc": started,
             "finished_utc": datetime.now(timezone.utc).isoformat(), "discovered": len(unique),
             "counts": counts, "records": rows}
    (root / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (root / "README.txt").write_text(
        "Historical public metadata snapshot; no model weights or executable files.\n"
        "Each saved manifest is unchanged and pinned to a source revision.\n"
        "Source attribution and reported licenses are recorded in index.json.\n"
        "Original rights and model licenses remain applicable. Missing, gated, GGUF,\n"
        "and failed records are explicitly listed; this is not a full historical census.\n",
        encoding="utf-8")
    paths = sorted(p for p in root.rglob("*") if p.is_file())
    (root / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n"
        for p in paths), encoding="utf-8")
    print(json.dumps({k: v for k, v in index.items() if k != "records"}, indent=2))
    if not counts.get("saved"):
        raise RuntimeError("No manifests archived")

if __name__ == "__main__":
    main()
