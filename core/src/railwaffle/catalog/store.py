"""Project-local SQLite storage for saved track revisions."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

_SCHEMA_VERSION = 1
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


def _check_asset_id(asset_id: str) -> None:
    if not isinstance(asset_id, str) or not asset_id.strip():
        raise ValueError("asset_id must be a non-empty string")


class Catalog:
    def __init__(self, path: Path):
        self.path = path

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
        if version == 0:
            with db:
                db.execute("BEGIN IMMEDIATE")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    if db.execute("SELECT 1 FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' LIMIT 1").fetchone():
                        raise ValueError("catalog path contains an unrecognized SQLite database")
                    for definition in _SCHEMA:
                        db.execute(definition)
                    db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
                    version = _SCHEMA_VERSION
        if version != _SCHEMA_VERSION:
            raise ValueError(f"unsupported catalog schema version {version}")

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
        if revision is not None and (type(revision) is not int or revision < 1):
            raise ValueError("revision must be a positive integer")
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

    def list(self) -> list[dict]:
        with self._connection() as db:
            rows = db.execute("""
                SELECT assets.id AS asset_id, assets.name, MAX(revisions.revision) AS latest_revision
                FROM assets JOIN revisions ON revisions.asset_id = assets.id
                GROUP BY assets.id
                ORDER BY assets.name COLLATE NOCASE, assets.id
            """)
            return [dict(row) for row in rows]
