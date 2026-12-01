"""Project-local SQLite storage for saved track revisions."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from railwaffle.catalog import layout_reference
from railwaffle.catalog.blobs import Blobs, package_files
from railwaffle.catalog.layout import encode_snapshot
from railwaffle.manufacturing.support_free import load_flat_stl

_SCHEMA_VERSION = 5
_SCHEMA = (
    """
    CREATE TABLE assets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE revisions (
        asset_id TEXT NOT NULL REFERENCES assets(id),
        revision INTEGER NOT NULL CHECK (revision > 0),
        source_hash TEXT NOT NULL,
        snapshot TEXT NOT NULL,
        PRIMARY KEY (asset_id, revision)
    )
    """,
)
_GEOMETRY_SCHEMA = (
    """
    CREATE TABLE geometry (
        asset_id TEXT NOT NULL,
        revision INTEGER NOT NULL,
        plan_key TEXT NOT NULL,
        package_id TEXT NOT NULL,
        receipt TEXT NOT NULL,
        PRIMARY KEY (asset_id, revision, package_id),
        UNIQUE (asset_id, revision, plan_key),
        FOREIGN KEY (asset_id, revision) REFERENCES revisions (asset_id, revision)
    )
    """,
    """
    CREATE TABLE production (
        asset_id TEXT PRIMARY KEY,
        revision INTEGER NOT NULL,
        package_id TEXT NOT NULL,
        FOREIGN KEY (asset_id, revision, package_id) REFERENCES geometry (asset_id, revision, package_id)
    )
    """,
)
_COMMERCIAL_SCHEMA = """
    CREATE TABLE commercial_profiles (
        id TEXT PRIMARY KEY,
        profile TEXT NOT NULL
    )
"""
_STOCK_SCHEMA = """
    CREATE TABLE print_stock (
        asset_id TEXT NOT NULL,
        revision INTEGER NOT NULL,
        package_id TEXT NOT NULL,
        on_hand INTEGER NOT NULL CHECK (on_hand BETWEEN 0 AND 2147483647),
        PRIMARY KEY (asset_id, revision, package_id),
        FOREIGN KEY (asset_id, revision, package_id) REFERENCES geometry (asset_id, revision, package_id)
    )
"""
_LAYOUT_SCHEMA = """
    CREATE TABLE layouts (
        layout_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        name_key TEXT NOT NULL UNIQUE,
        revision INTEGER NOT NULL CHECK (revision > 0),
        snapshot TEXT NOT NULL
    )
"""


def _check_asset_id(asset_id: str) -> None:
    if not isinstance(asset_id, str) or not asset_id.strip():
        raise ValueError("asset_id must be a non-empty string")


def _check_revision(revision: int) -> None:
    if type(revision) is not int or revision < 1:
        raise ValueError("revision must be a positive integer")


class Catalog:
    def __init__(self, path: Path):
        self.path = path
        self.blobs = Blobs(path.parent / "blobs")
        self.references = Blobs(path.parent / "layout-references")

    @contextmanager
    def _connection(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            self._initialize(db)
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _initialize(db: sqlite3.Connection) -> None:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version in (0, 1, 2, 3, 4):
            with db:
                db.execute("BEGIN IMMEDIATE")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    if db.execute("SELECT 1 FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' LIMIT 1").fetchone():
                        raise ValueError("catalog path contains an unrecognized SQLite database")
                    for definition in _SCHEMA:
                        db.execute(definition)
                    version = 1
                if version == 1:
                    for definition in _GEOMETRY_SCHEMA:
                        db.execute(definition)
                    version = 2
                if version == 2:
                    db.execute(_COMMERCIAL_SCHEMA)
                    version = 3
                if version == 3:
                    db.execute(_STOCK_SCHEMA)
                    version = 4
                if version == 4:
                    db.execute(_LAYOUT_SCHEMA)
                    db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
                    version = _SCHEMA_VERSION
        if version != _SCHEMA_VERSION:
            raise ValueError(f"unsupported catalog schema version {version}")

    def save_layout(self, name: str, snapshot: dict, layout_id: str | None = None, revision: int | None = None) -> dict:
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
            raise ValueError("layout name must contain 1 to 80 characters")
        name = name.strip()
        name_key = name.casefold()
        if layout_id is not None:
            _check_asset_id(layout_id)
            _check_revision(revision)
        elif revision is not None:
            raise ValueError("a revision requires a saved layout ID")
        encoded = encode_snapshot(snapshot)
        reference = snapshot.get("reference")
        if reference is not None:
            layout_reference.preview(self.references.read(reference["sha256"]), reference["filename"], reference["page"], render=False)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM layouts WHERE name_key = ? AND layout_id IS NOT ?", (name_key, layout_id)).fetchone():
                raise ValueError("a layout with that name already exists")
            if layout_id is None:
                layout_id, revision = uuid4().hex, 1
                db.execute("INSERT INTO layouts (layout_id, name, name_key, revision, snapshot) VALUES (?, ?, ?, ?, ?)",
                           (layout_id, name, name_key, revision, encoded))
            else:
                updated = db.execute("""
                    UPDATE layouts SET name = ?, name_key = ?, revision = revision + 1, snapshot = ?
                    WHERE layout_id = ? AND revision = ?
                """, (name, name_key, encoded, layout_id, revision))
                if updated.rowcount != 1:
                    raise ValueError("the saved layout changed; reopen it before saving again")
                revision += 1
        return {"layout_id": layout_id, "name": name, "revision": revision}

    def get_layout(self, layout_id: str) -> dict:
        _check_asset_id(layout_id)
        with self._connection() as db:
            row = db.execute("SELECT layout_id, name, revision, snapshot FROM layouts WHERE layout_id = ?", (layout_id,)).fetchone()
        if row is None:
            raise KeyError(f"layout {layout_id}")
        record = dict(row)
        record["snapshot"] = json.loads(record["snapshot"])
        encode_snapshot(record["snapshot"])
        return record

    def list_layouts(self) -> list[dict]:
        with self._connection() as db:
            return [dict(row) for row in db.execute("SELECT layout_id, name, revision FROM layouts ORDER BY name_key")]

    def import_layout_reference(self, filename: str, content: str) -> dict:
        data = layout_reference.decode_source(content)
        render = layout_reference.preview(data, filename)
        digest = hashlib.sha256(data).hexdigest()
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            with TemporaryDirectory(dir=self.path.parent, prefix="layout-reference-") as staging:
                source = Path(staging) / "reference"
                source.write_bytes(data)
                self.references.put(source, digest)
        return {"sha256": digest, "preview": render}

    def view_layout_reference(self, filename: str, sha256: str, page: int) -> dict:
        return layout_reference.preview(self.references.read(sha256), filename, page)

    def record_commercial(self, profile: dict) -> dict:
        encoded = json.dumps(profile, sort_keys=True, separators=(",", ":"), allow_nan=False)
        profile_id = hashlib.sha256(encoded.encode()).hexdigest()
        with self._connection() as db:
            db.execute("INSERT INTO commercial_profiles (id, profile) VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                       (profile_id, encoded))
        return dict(profile, profile_id=profile_id)

    def list_commercial(self) -> list[dict]:
        with self._connection() as db:
            rows = db.execute("""
                SELECT id, profile FROM commercial_profiles
                ORDER BY json_extract(profile, '$.manufacturer') COLLATE NOCASE,
                         json_extract(profile, '$.family') COLLATE NOCASE,
                         json_extract(profile, '$.component') COLLATE NOCASE, id
            """)
            return [dict(json.loads(row["profile"]), profile_id=row["id"]) for row in rows]

    def get_commercial(self, profile_id: str) -> dict:
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise ValueError("Choose a measured commercial profile")
        with self._connection() as db:
            row = db.execute("SELECT profile FROM commercial_profiles WHERE id = ?", (profile_id,)).fetchone()
        if row is None:
            raise KeyError(f"commercial profile {profile_id}")
        return dict(json.loads(row["profile"]), profile_id=profile_id)

    @staticmethod
    def _asset(db: sqlite3.Connection, asset_id: str) -> sqlite3.Row:
        asset = db.execute("SELECT id, name FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if asset is None:
            raise KeyError(f"asset {asset_id}")
        return asset

    @staticmethod
    def _record(asset: sqlite3.Row, revision: int, source_hash: str, snapshot: str) -> dict:
        return {"asset_id": asset["id"], "name": asset["name"], "revision": revision,
                "source_hash": source_hash, "snapshot": json.loads(snapshot)}

    def save(self, source_hash: str, snapshot: dict, *, name: str | None = None, asset_id: str | None = None) -> dict:
        if name is not None and (not isinstance(name, str) or not name.strip()):
            raise ValueError("name must be a non-empty string")
        if asset_id is None and name is None:
            raise ValueError("a new asset requires a name")
        if asset_id is not None:
            _check_asset_id(asset_id)
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if asset_id is None:
                asset_id = uuid4().hex
                db.execute("INSERT INTO assets (id, name) VALUES (?, ?)", (asset_id, name.strip()))
            asset = self._asset(db, asset_id)
            if name is not None and name.strip() != asset["name"]:
                raise ValueError("the supplied name does not match the saved asset")
            return self._append(db, asset, source_hash, encoded)

    def _append(self, db: sqlite3.Connection, asset: sqlite3.Row, source_hash: str, encoded: str) -> dict:
        asset_id = asset["id"]
        latest = db.execute(
            "SELECT revision, source_hash, snapshot FROM revisions WHERE asset_id = ? ORDER BY revision DESC LIMIT 1",
            (asset_id,),
        ).fetchone()
        if latest is not None and (latest["source_hash"], latest["snapshot"]) == (source_hash, encoded):
            return self._record(asset, latest["revision"], source_hash, encoded)
        revision = 1 if latest is None else latest["revision"] + 1
        db.execute(
            "INSERT INTO revisions (asset_id, revision, source_hash, snapshot) VALUES (?, ?, ?, ?)",
            (asset_id, revision, source_hash, encoded),
        )
        return self._record(asset, revision, source_hash, encoded)

    def get(self, asset_id: str, revision: int | None = None) -> dict:
        _check_asset_id(asset_id)
        if revision is not None:
            _check_revision(revision)
        with self._connection() as db:
            asset = self._asset(db, asset_id)
            if revision is None:
                row = db.execute(
                    "SELECT revision, source_hash, snapshot FROM revisions WHERE asset_id = ? ORDER BY revision DESC LIMIT 1",
                    (asset_id,),
                ).fetchone()
            else:
                row = db.execute(
                    "SELECT revision, source_hash, snapshot FROM revisions WHERE asset_id = ? AND revision = ?",
                    (asset_id, revision),
                ).fetchone()
            if row is None:
                raise KeyError(f"revision {revision} for asset {asset_id}")
            return self._record(asset, row["revision"], row["source_hash"], row["snapshot"])

    def list(self, details: bool = False) -> list[dict]:
        if type(details) is not bool:
            raise ValueError("details must be a boolean")
        with self._connection() as db:
            if details:
                return [dict(row) for row in db.execute("""
                    SELECT a.id AS asset_id, a.name, r.revision AS latest_revision,
                           json_extract(r.snapshot, '$.params.kind') AS kind,
                           json_extract(r.snapshot, '$.params.scale_id') AS scale_id,
                           p.revision AS production_revision
                    FROM assets a JOIN revisions r ON r.asset_id = a.id
                    LEFT JOIN production p ON p.asset_id = a.id
                    WHERE r.revision = (SELECT MAX(revision) FROM revisions WHERE asset_id = a.id)
                    ORDER BY a.name COLLATE NOCASE, a.id
                """)]
            rows = db.execute("""
                SELECT assets.id AS asset_id, assets.name, MAX(revisions.revision) AS latest_revision
                FROM assets JOIN revisions ON revisions.asset_id = assets.id
                GROUP BY assets.id
                ORDER BY assets.name COLLATE NOCASE, assets.id
            """)
            return [dict(row) for row in rows]

    def history(self, asset_id: str) -> list[dict]:
        _check_asset_id(asset_id)
        with self._connection() as db:
            self._asset(db, asset_id)
            rows = db.execute("""
                SELECT r.revision, r.source_hash, COUNT(g.package_id) AS package_count,
                       COALESCE(p.revision = r.revision, 0) AS production
                FROM revisions r
                LEFT JOIN geometry g ON g.asset_id = r.asset_id AND g.revision = r.revision
                LEFT JOIN production p ON p.asset_id = r.asset_id
                WHERE r.asset_id = ?
                GROUP BY r.revision
                ORDER BY r.revision DESC
            """, (asset_id,))
            return [dict(row, production=bool(row["production"])) for row in rows]

    def _checked_receipt(self, receipt: str) -> dict:
        package = json.loads(receipt)
        for item in package["files"]:
            self.blobs.verify(item["sha256"])
        return package

    def geometry(self, asset_id: str, revision: int) -> list[dict]:
        _check_revision(revision)
        self.get(asset_id, revision)
        with self._connection() as db:
            rows = db.execute(
                "SELECT receipt FROM geometry WHERE asset_id = ? AND revision = ? ORDER BY package_id",
                (asset_id, revision),
            )
            return [self._checked_receipt(row["receipt"]) for row in rows]

    def resolve_print_geometry(self, asset_id: str, revision: int | None, package_id: str | None) -> tuple[dict, dict]:
        _check_asset_id(asset_id)
        if revision is not None:
            _check_revision(revision)
        if package_id is not None and (revision is None or not isinstance(package_id, str) or not package_id):
            raise ValueError("a package selection requires a revision and a package_id")
        with self._connection() as db:
            self._asset(db, asset_id)
            if revision is None:
                selected = db.execute("SELECT revision, package_id FROM production WHERE asset_id = ?", (asset_id,)).fetchone()
                if selected is None:
                    raise ValueError(f"asset {asset_id} has no selected production revision")
                revision, package_id = selected["revision"], selected["package_id"]
            candidates = db.execute("""
                SELECT receipt FROM geometry WHERE asset_id = ? AND revision = ?
                  AND (? IS NULL OR package_id = ?)
                  AND EXISTS (SELECT 1 FROM json_each(receipt, '$.formats') WHERE value = 'stl')
            """, (asset_id, revision, package_id, package_id)).fetchall()
            if len(candidates) != 1:
                raise ValueError("choose one verified STL package for the specified asset revision")
            receipt = self._checked_receipt(candidates[0]["receipt"])
        return self.get(asset_id, revision), receipt

    def stock_counts(self, keys) -> dict[tuple[str, int, str], int]:
        """Read all resolved package counts from a single SQLite snapshot."""
        counts = {}
        with self._connection() as db:
            db.execute("BEGIN")
            for key in keys:
                row = db.execute("""
                    SELECT on_hand FROM print_stock WHERE asset_id = ? AND revision = ? AND package_id = ?
                """, key).fetchone()
                counts[key] = row["on_hand"] if row else 0
        return counts

    def stock(self, asset_id: str, revision: int, package_id: str, *, on_hand: int | None = None) -> dict:
        _check_revision(revision)
        if not isinstance(package_id, str) or not package_id:
            raise ValueError("package_id must be a non-empty string")
        self.resolve_print_geometry(asset_id, revision, package_id)
        key = (asset_id, revision, package_id)
        if on_hand is None:
            on_hand = self.stock_counts([key])[key]
        else:
            with self._connection() as db:
                db.execute("""
                    INSERT INTO print_stock (asset_id, revision, package_id, on_hand) VALUES (?, ?, ?, ?)
                    ON CONFLICT(asset_id, revision, package_id) DO UPDATE SET on_hand = excluded.on_hand
                """, (*key, on_hand))
        return {"asset_id": asset_id, "revision": revision, "package_id": package_id, "on_hand": on_hand}

    @staticmethod
    def _matching_geometry(db: sqlite3.Connection, asset_id: str, revision: int, plan_key: str):
        return db.execute("SELECT receipt FROM geometry WHERE asset_id = ? AND revision = ? AND plan_key = ?",
                          (asset_id, revision, plan_key)).fetchone()

    def matching_geometry(self, asset_id: str, revision: int, plan_key: str) -> dict | None:
        with self._connection() as db:
            previous = self._matching_geometry(db, asset_id, revision, plan_key)
            return self._checked_receipt(previous["receipt"]) if previous else None

    def attach(self, asset_id: str, revision: int, plan_key: str, folder: Path, manifest: dict) -> dict:
        files = package_files(folder, manifest)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            return self._attach(db, asset_id, revision, plan_key, folder, manifest, files)

    def _attach(self, db, asset_id, revision, plan_key, folder, manifest, files) -> dict:
        package_id = files[-1]["sha256"]
        receipt = {"package_id": package_id, "plan_id": manifest["plan_id"], "formats": list(manifest["formats"]),
                   "files": files}
        previous = self._matching_geometry(db, asset_id, revision, plan_key)
        if previous:
            return self._checked_receipt(previous["receipt"])
        db.execute("""
            INSERT INTO geometry (asset_id, revision, plan_key, package_id, receipt) VALUES (?, ?, ?, ?, ?)
        """, (asset_id, revision, plan_key, package_id, json.dumps(receipt, allow_nan=False)))
        for item in files:
            self.blobs.put(folder / item["file"], item["sha256"])
        return receipt

    def save_return(self, asset_id: str, snapshot: dict, folder: Path, manifest: dict) -> dict:
        files = package_files(folder, manifest)
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            record = self._append(db, self._asset(db, asset_id), manifest["source_hash"], encoded)
            package = self._attach(db, asset_id, record["revision"], manifest["plan_id"], folder, manifest, files)
        return {"record": record, "package": package}

    def set_production(self, asset_id: str, revision: int, package_id: str) -> dict:
        _check_revision(revision)
        self.get(asset_id, revision)
        if not isinstance(package_id, str) or not package_id:
            raise ValueError("package_id must be a non-empty string")
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT receipt FROM geometry WHERE asset_id = ? AND revision = ? AND package_id = ?",
                (asset_id, revision, package_id),
            ).fetchone()
            if row is None:
                raise KeyError("geometry package for this revision")
            package = self._checked_receipt(row["receipt"])
            if "stl" not in package["formats"]:
                raise ValueError("production requires a verified STL for every part")
            for item in package["files"]:
                if item["role"] == "stl":
                    load_flat_stl(self.blobs.read(item["sha256"]))
            db.execute("""
                INSERT INTO production (asset_id, revision, package_id) VALUES (?, ?, ?)
                ON CONFLICT(asset_id) DO UPDATE SET revision = excluded.revision, package_id = excluded.package_id
            """, (asset_id, revision, package_id))
        return {"asset_id": asset_id, "revision": revision, "package_id": package_id}
