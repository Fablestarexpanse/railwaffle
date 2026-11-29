"""Publish a byte-identical, independently editable copy of a saved STEP."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep


def export_copy(target: Path, digest: str, data: bytes) -> tuple[Path, bool]:
    folder = target / f"rw_step_{digest[:20]}"
    destination = folder / "track.step"

    def existing() -> tuple[Path, bool]:
        if (folder.is_symlink() or folder.is_junction() or destination.is_symlink()
            or not destination.is_file() or destination.read_bytes() != data):
            raise ValueError(f"STEP handoff conflict at {destination}")
        return destination, True

    if folder.exists() or folder.is_symlink() or folder.is_junction():
        return existing()
    with TemporaryDirectory(prefix=".rw-handoff-", dir=target) as staging:
        pending = Path(staging) / "handoff"
        pending.mkdir()
        (pending / destination.name).write_bytes(data)
        for delay in (0.025, 0.05, 0.1, 0.2, 0.4, None):
            try:
                pending.rename(folder)
                break
            except OSError as error:
                if folder.exists() or folder.is_symlink() or folder.is_junction():
                    return existing()
                if delay is None or getattr(error, "winerror", None) != 5:
                    raise
                sleep(delay)
    return destination, False
