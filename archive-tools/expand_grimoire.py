#!/usr/bin/env python3
"""Public catalogue expansion. Never fetch weights, execute model code or authenticate to HF."""
import argparse
from collections import Counter
import concurrent.futures
import dataclasses
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import threading
import time

from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.utils import EntryNotFoundError, GatedRepoError, HfHubHTTPError

SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
LIMIT = 2_000_000
LOCK = threading.Lock()
ALLOWED = {"readme.md", "reproduce.json", "quantization_config.json", "quantize_config.json", "config.json", "quantization.json"}

def jsonable(obj):
    if dataclasses.is_dataclass(obj):
        return jsonable(dataclasses.asdict(obj))
    if hasattr(obj, "to_dict"):
        return jsonable(obj.to_dict())
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [jsonable(v) for v in obj]
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, datetime):
        return obj.isoformat()
    return str(obj)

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

def error_record(exc):
    return {"type": type(exc).__name__, "status_code": getattr(getattr(exc, "response", None), "status_code", None),
            "message": str(exc)[:300]}

def put(root, raw):
    digest = hashlib.sha256(raw).hexdigest()
    relative = f"blobs/{digest[:2]}/{digest}"
    with LOCK:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(raw)
    return {"sha256": digest, "bytes": len(raw), "blob": relative}

def allowed_file(path):
    parts = path.split("/")
    return len(parts) <= 8 and all(SAFE.fullmatch(p) for p in parts) and parts[-1].lower() in ALLOWED

def manifest_file(path):
    return path.rsplit("/", 1)[-1].lower() == "reproduce.json"

def capture(root, model_id, revision, path, size=None):
    if not SHA.fullmatch(revision) or not allowed_file(path):
        raise ValueError("Invalid source revision or metadata path")
    rec = {"path": path, "revision": revision,
           "source": f"https://huggingface.co/{model_id}/resolve/{revision}/{path}"}
    if size is not None and size > LIMIT:
        return dict(rec, status="size_limit", reported_bytes=size)
    try:
        # HEAD metadata enforces the limit before downloading even if the listing omits size.
        from huggingface_hub import get_hf_file_metadata, hf_hub_url
        meta = retry(lambda: get_hf_file_metadata(hf_hub_url(model_id, path, revision=revision), token=False))
        if meta.size is None or meta.size > LIMIT:
            return dict(rec, status="size_limit_or_unknown", reported_bytes=meta.size)
        raw = Path(retry(lambda: hf_hub_download(model_id, path, revision=revision, token=False))).read_bytes()
        if len(raw) != meta.size or len(raw) > LIMIT:
            raise ValueError("Unexpected byte count")
        if path.lower().endswith(".json"):
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ValueError("Not a JSON object")
        else:
            raw.decode("utf-8")
        return dict(rec, status="saved", **put(root, raw))
    except GatedRepoError as exc:
        return dict(rec, status="restricted", detail=error_record(exc))
    except EntryNotFoundError:
        return dict(rec, status="missing")
    except HfHubHTTPError as exc:
        status = getattr(exc.response, "status_code", None)
        return dict(rec, status="restricted" if status in (401, 403) else "error", detail=error_record(exc))
    except Exception as exc:
        return dict(rec, status="error", detail=error_record(exc))

def public_fields(info):
    keys = ("id", "sha", "author", "created_at", "last_modified", "private", "gated",
            "tags", "pipeline_tag", "library_name", "card_data", "config", "gguf",
            "safetensors", "likes", "downloads", "downloads_all_time")
    return {k: jsonable(getattr(info, k, None)) for k in keys}

def relations(info):
    tags = info.tags or []
    card = jsonable(getattr(info, "card_data", None))
    result = []
    for tag in tags:
        if tag.startswith("base_model:"):
            result.append({"value": tag[len("base_model:"):], "evidence": "hub_tag"})
    if isinstance(card, dict):
        for key in ("base_model", "base_model_relation"):
            val = card.get(key)
            if val is not None:
                result.append({"value": val, "evidence": "card_data." + key})
    return result

def collect(item, root):
    model_id, baseline, discovery = item
    row = {"model": model_id, "source": "https://huggingface.co/" + model_id,
           "baseline_status": (baseline or {}).get("status"), "baseline_record": baseline,
           "current_discovery": discovery, "files": [], "history": {}, "relationships": []}
    try:
        parts = model_id.split("/")
        if len(parts) != 2 or not all(SAFE.fullmatch(p) for p in parts):
            raise ValueError("Invalid model ID")
        api = HfApi(token=False)
        info = retry(lambda: api.model_info(model_id, files_metadata=True, token=False))
        rev = info.sha
        if not rev or not SHA.fullmatch(rev):
            raise ValueError("Invalid revision")
        row["revision"] = rev
        row["metadata"] = public_fields(info)
        row["relationships"] = relations(info)
        row["gated"] = bool(info.gated)
        row["gguf"] = "gguf" in (info.tags or [])
        siblings = info.siblings or []
        row["file_inventory"] = [{"path": s.rfilename, "bytes": s.size,
                                  "blob_id": s.blob_id} for s in siblings]
        candidates = [(s.rfilename, s.size) for s in siblings if allowed_file(s.rfilename)]
        # Public card may be available even when the file listing is unavailable.
        if not any(p.lower() == "readme.md" for p, _ in candidates):
            candidates.append(("README.md", None))
        for path, size in candidates:
            row["files"].append(capture(root, model_id, rev, path, size))
        found = any(f["status"] == "saved" and manifest_file(f["path"]) for f in row["files"])
        # Bounded history search: every ungated missing original manifest receives up to
        # 20 revisions; GGUF derivatives receive up to 3 plus manifest-related commits.
        if not found and not row["gated"]:
            try:
                commits = retry(lambda: api.list_repo_commits(model_id, repo_type="model", token=False))
                budget = 3 if row["gguf"] and row["baseline_status"] != "missing_manifest" else 20
                selected = [c for c in commits if c.commit_id != rev][:budget]
                related = [c for c in commits if c.commit_id != rev and
                           re.search(r"reproduc|manifest", (c.title or "") + " " + (c.message or ""), re.I)]
                selected = list({c.commit_id: c for c in selected + related[:10]}.values())
                row["history"] = {"commits_reported": len(commits), "budget_recent": budget,
                                  "budget_related": 10, "inspected": [], "status": "bounded_search"}
                for commit in selected:
                    if not SHA.fullmatch(commit.commit_id):
                        continue
                    paths = retry(lambda: api.list_repo_files(model_id, revision=commit.commit_id, token=False))
                    row["history"]["inspected"].append(commit.commit_id)
                    for path in paths:
                        if allowed_file(path) and manifest_file(path):
                            row["files"].append(capture(root, model_id, commit.commit_id, path))
                    if any(f["status"] == "saved" and manifest_file(f["path"]) for f in row["files"]):
                        break
            except Exception as exc:
                row["history"]["status"] = "error"
                row["history"]["detail"] = error_record(exc)
        elif row["gated"]:
            row["history"] = {"status": "restricted_not_searched"}
        else:
            row["history"] = {"status": "current_manifest_present"}
        row["status"] = "catalogued"
    except HfHubHTTPError as exc:
        row["status"] = "restricted_or_unavailable" if getattr(exc.response, "status_code", None) in (401, 403, 404) else "error"
        row["detail"] = error_record(exc)
    except Exception as exc:
        row["status"] = "error"
        row["detail"] = error_record(exc)
    return row

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    base_bytes = args.baseline.read_bytes()
    base = json.loads(base_bytes)
    prior = {r["model"]: r for r in base["records"]}
    if len(prior) != base["discovered"] or len(prior) < 723:
        raise ValueError("Incomplete baseline catalogue")
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    api = HfApi(token=False)
    live = {m.id: public_fields(m) for m in api.list_models(filter=["heretic", "reproducible"],
            sort="created_at", expand=["gated", "tags", "sha"], token=False)}
    items = [(i, prior.get(i), live.get(i)) for i in sorted(set(prior) | set(live))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda item: collect(item, root), items))
    groups = {}
    counts = Counter()
    for row in rows:
        counts[row["status"]] += 1
        if row.get("gguf"): counts["gguf_catalogued"] += 1
        if row.get("gated"): counts["gated_catalogued"] += 1
        if row.get("history", {}).get("status") == "error": counts["history_errors"] += 1
        saved = [f for f in row["files"] if f["status"] == "saved"]
        manifests = [f for f in saved if manifest_file(f["path"])]
        counts["manifest_repositories"] += bool(manifests)
        counts["model_cards"] += any(f["path"].lower() == "readme.md" for f in saved)
        counts["manifest_records"] += len(manifests)
        counts["new_manifest_repositories"] += bool(manifests) and row["baseline_status"] != "saved"
        counts["historical_manifest_repositories"] += any(f["revision"] != row.get("revision") for f in manifests)
        counts["file_errors"] += sum(f["status"] == "error" for f in row["files"])
        counts["restricted_files"] += sum(f["status"] == "restricted" for f in row["files"])
        for f in manifests:
            groups.setdefault(f["sha256"], []).append({"model": row["model"], "path": f["path"], "revision": f["revision"]})
    counts["unique_manifest_blobs"] = len(groups)
    index = {"schema": 2, "baseline_sha256": hashlib.sha256(base_bytes).hexdigest(),
             "baseline_discovered": len(prior), "live_discovered": len(live), "discovered": len(items),
             "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
             "counts": dict(counts), "manifest_groups": groups, "records": rows,
             "scope": "Anonymous public metadata. Bounded history only. No weights or executable files."}
    (root / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (root / "baseline-index.json").write_bytes(base_bytes)
    (root / "README.txt").write_text(
        "Expanded public catalogue. Files are stored by SHA-256 under blobs/; index.json maps each source to its blob.\n"
        "Repository relationships are source-reported, not inferred equivalence. Gated files are not accessed with credentials.\n"
        "Historical recovery is bounded and does not guarantee recovery of deleted or inaccessible files. Original rights apply.\n",
        encoding="utf-8")
    paths = sorted(p for p in root.rglob("*") if p.is_file())
    (root / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n"
        for p in paths), encoding="utf-8")
    print(json.dumps({k: v for k, v in index.items() if k not in ("records", "manifest_groups")}, indent=2))
    if not counts["catalogued"]:
        raise RuntimeError("No current metadata collected")

if __name__ == "__main__":
    main()
