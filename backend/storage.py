"""Operational storage manager with path confinement, versioning, and SHA-256 checksums."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from backend.config import settings

STORAGE_SUBDIRS = (
    "satellite",
    "rasters",
    "shorelines",
    "transects",
    "comparisons",
    "change_results",
    "figures",
    "exports",
    "logs",
    "uploads",
)


def ensure_storage_tree(base: Path | None = None) -> Path:
    root = (base or settings.storage_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for sub in STORAGE_SUBDIRS:
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root


def confine_path(target: str | Path, base: Path | None = None) -> Path:
    root = ensure_storage_tree(base)
    resolved = Path(target).resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError(f"Path traversal rejected: {resolved} is outside {root}")
    return resolved


def confine_any_allowed(target: str | Path) -> Path:
    """Allow reading from storage/, data/processed/, data/results/, data/uploads/ only."""
    resolved = Path(target).resolve()
    allowed_roots = [
        ensure_storage_tree(),
        (settings.data_dir / "processed").resolve(),
        (settings.data_dir / "results").resolve(),
        (settings.data_dir / "uploads").resolve(),
        (settings.data_dir / "logs").resolve(),
    ]
    for r in allowed_roots:
        if resolved == r or r in resolved.parents:
            return resolved
    raise ValueError("Access denied: path outside authorized geospatial storage directories.")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_versioned_json(category: str, filename: str, payload: dict | list, base: Path | None = None) -> tuple[Path, str, int]:
    """Write JSON atomically into storage/<category>/<filename>, preserving prior version if present."""
    root = ensure_storage_tree(base)
    dest = confine_path(root / category / filename, root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        archive_dir = dest.parent / "_versions"
        archive_dir.mkdir(parents=True, exist_ok=True)
        existing_hash = sha256_file(dest)[:10]
        backup = archive_dir / f"{dest.stem}_{existing_hash}{dest.suffix}"
        if not backup.exists():
            shutil.copy2(dest, backup)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, dest)
    return dest, sha256_file(dest), dest.stat().st_size


def write_versioned_bytes(category: str, filename: str, content: bytes, base: Path | None = None) -> tuple[Path, str, int]:
    root = ensure_storage_tree(base)
    dest = confine_path(root / category / filename, root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        archive_dir = dest.parent / "_versions"
        archive_dir.mkdir(parents=True, exist_ok=True)
        existing_hash = sha256_file(dest)[:10]
        backup = archive_dir / f"{dest.stem}_{existing_hash}{dest.suffix}"
        if not backup.exists():
            shutil.copy2(dest, backup)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.write_bytes(content)
    os.replace(tmp, dest)
    return dest, sha256_file(dest), dest.stat().st_size


def storage_usage_summary(base: Path | None = None) -> dict:
    root = ensure_storage_tree(base)
    summary: dict[str, dict] = {}
    total_bytes = 0
    total_files = 0
    for sub in STORAGE_SUBDIRS:
        p = root / sub
        files = [f for f in p.rglob("*") if f.is_file()]
        sz = sum(f.stat().st_size for f in files)
        summary[sub] = {"files": len(files), "bytes": sz}
        total_bytes += sz
        total_files += len(files)
    return {"storage_root": str(root), "total_files": total_files, "total_bytes": total_bytes, "categories": summary}
