"""Verified files stored by their SHA-256 digest."""

import hashlib
import json
import re
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile

_DIGEST = re.compile(r"[0-9a-f]{64}")


def _digest(path: Path) -> str:
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError(f"missing catalog file {path.name}")
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def package_files(folder: Path, manifest: dict) -> list[dict]:
    manifest_path = folder / "manufacturing.json"
    manifest_digest = _digest(manifest_path)
    stored_manifest = json.loads(manifest_path.read_bytes())
    if stored_manifest != json.loads(json.dumps(manifest, allow_nan=False)):
        raise ValueError("catalog package manifest differs from verified delivery")
    parts = {part["id"] for part in manifest["parts"]}
    expected = {(part_id, fmt) for part_id in parts for fmt in manifest["formats"]}
    files = []
    for item in manifest["files"]:
        key = (item["part_id"], item["format"])
        if key not in expected or item["verification"]["ok"] is not True or item["verification"]["errors"]:
            raise ValueError("catalog geometry requires complete verified files")
        expected.remove(key)
        name = item["file"]
        if name != f"{key[0]}.{key[1]}" or Path(name).name != name:
            raise ValueError("invalid catalog geometry file name")
        files.append({"file": name, "role": key[1], "part_id": key[0], "sha256": item["sha256"]})
    if not parts or expected:
        raise ValueError("catalog geometry requires complete verified files")
    files.append({"file": "ASSEMBLY.md", "role": "assembly", "sha256": manifest["assembly_sha256"]})
    files.append({"file": "manufacturing.json", "role": "manifest", "sha256": manifest_digest})
    for item in files:
        if _digest(folder / item["file"]) != item["sha256"]:
            raise ValueError(f"catalog package hash differs for {item['file']}")
    return files


class Blobs:
    def __init__(self, directory: Path):
        self.directory = directory

    def _path(self, digest: str) -> Path:
        if not _DIGEST.fullmatch(digest):
            raise ValueError("invalid catalog file hash")
        if self.directory.resolve() != self.directory:
            raise ValueError("catalog blob directory redirects elsewhere")
        return self.directory / digest

    def verify(self, digest: str) -> None:
        path = self._path(digest)
        if _digest(path) != digest:
            raise ValueError(f"corrupt catalog file {digest}")

    def read(self, digest: str) -> bytes:
        path = self._path(digest)
        if path.is_symlink() or path.is_junction() or not path.is_file():
            raise ValueError(f"missing catalog file {digest}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"corrupt catalog file {digest}")
        return data

    def put(self, source: Path, digest: str) -> None:
        """Copy, verify, and publish one blob under the catalog writer transaction."""
        dest = self._path(digest)
        if dest.exists() or dest.is_symlink() or dest.is_junction():
            self.verify(digest)
            return
        self.directory.mkdir(exist_ok=True)
        staged = None
        try:
            with NamedTemporaryFile(dir=self.directory, delete=False) as handle:
                staged = Path(handle.name)
                with source.open("rb") as original:
                    shutil.copyfileobj(original, handle)
            if _digest(staged) != digest:
                raise ValueError(f"catalog package changed while copying {source.name}")
            staged.replace(dest)
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
