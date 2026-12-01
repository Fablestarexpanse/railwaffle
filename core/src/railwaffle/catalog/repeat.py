"""Arrange and publish saved track meshes in their flat print orientation."""

import hashlib
import json
from dataclasses import asdict
from math import cos, pi, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from railwaffle.manufacturing.bed import resolve_bed
from railwaffle.manufacturing.connectors import finite_number
from railwaffle.manufacturing.packing import pack_orientations
from railwaffle.manufacturing.support_free import load_flat_stl

_MAX_PARTS = 256
_ANGLES = (0, 90, *(angle for angle in range(5, 180, 5) if angle != 90))


def _json(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _orientations(mesh, bed, allowance):
    import numpy as np

    if mesh.bounds[1, 2] > bed.max_z_mm + 1e-5:
        return {}
    xy = mesh.vertices[:, :2]
    poses = {}
    for angle in _ANGLES:
        c, s = cos(radians(angle)), sin(radians(angle))
        points = xy @ np.array(((c, s), (-s, c)))
        x, y = points.min(axis=0) - allowance
        right, top = points.max(axis=0) + allowance
        if any(right - x <= x1 - x0 + 1e-9 and top - y <= y1 - y0 + 1e-9 for x0, y0, x1, y1 in bed.usable_rects):
            poses[angle] = (float(x), float(y), float(right), float(top))
    return poses


def _compatibility(saved, manifest, bed, material, *, fdm):
    model = saved["snapshot"]["model"]
    if model["rails"].get("integral"):
        if model["rail"]["head_width_mm"] < bed.nozzle_mm:
            raise ValueError("saved printed rails are narrower than the selected nozzle")
    elif model["seats"]["shoulder_width_mm"] < bed.nozzle_mm:
        raise ValueError("saved rail-seat shoulders are narrower than the selected nozzle")
    if fdm and any(min(detail["width"], detail["length"]) < bed.nozzle_mm for detail in model.get("sleeper_details", ())):
        raise ValueError("saved sleeper details are narrower than the selected nozzle")
    connector = manifest["options"]["connector"]
    if connector["style"] == "none" or not manifest["joints"]:
        return
    if connector["tongue_width_mm"] < bed.nozzle_mm:
        raise ValueError("saved connector tongue is narrower than the selected nozzle")
    calibration = connector["provenance"]
    if calibration["kind"] == "measured" and (
        calibration["printer_id"], calibration["nozzle_mm"], calibration["material"]
    ) != (bed.printer_id, bed.nozzle_mm, material):
        raise ValueError("saved connector calibration belongs to a different printer, nozzle, or material")


def prepare(catalog, items, printer, material, allowance_mm, filament_diameter_mm, *, use_inventory=False):
    if type(use_inventory) is not bool:
        raise ValueError("use_inventory must be a boolean")
    if not isinstance(items, list) or not 1 <= len(items) <= _MAX_PARTS:
        raise ValueError("items must be a non-empty list of up to 256 asset selections")
    if not isinstance(material, str) or not material.strip():
        raise ValueError("select a material for the repeat order")
    material = material.strip()
    if not finite_number(allowance_mm) or allowance_mm < 0.05:
        raise ValueError("print allowance must be at least 0.05 mm per side to keep copies separate")
    if not finite_number(filament_diameter_mm) or filament_diameter_mm <= 0:
        raise ValueError("filament diameter must be a positive number")
    bed = resolve_bed(printer)
    selected = {}
    for item in items:
        if not isinstance(item, dict) or set(item) - {"asset_id", "revision", "package_id", "quantity"}:
            raise ValueError("each item must specify an asset, quantity, and optional revision and package")
        quantity = item.get("quantity")
        if type(quantity) is not int or not 1 <= quantity <= _MAX_PARTS:
            raise ValueError("quantity must be a positive integer no greater than 256")
        record, receipt = catalog.resolve_print_geometry(item.get("asset_id"), item.get("revision"), item.get("package_id"))
        key = (record["asset_id"], record["revision"], receipt["package_id"])
        if key in selected:
            raise ValueError("combine quantities for duplicate order selections")
        selected[key] = record, receipt, quantity

    stock = catalog.stock_counts(selected) if use_inventory else {}
    inventory = []
    meshes, orientations, parts, selections = {}, {}, [], []
    volume_mm3 = rail_mm = 0.0
    connectors = 0
    for key in sorted(selected):
        record, receipt, quantity = selected[key]
        if use_inventory:
            on_hand = stock[key]
            from_stock = min(quantity, on_hand)
            inventory.append({"asset_id": key[0], "revision": key[1], "package_id": key[2],
                              "required": quantity, "on_hand": on_hand, "from_stock": from_stock,
                              "to_print": quantity - from_stock})
            quantity -= from_stock
            if not quantity:
                continue
        line = len(selections) + 1
        manifest = json.loads(catalog.blobs.read(receipt["package_id"]))
        _compatibility(record, manifest, bed, material, fdm=printer.get("process", "fdm") == "fdm")
        files = {item["part_id"]: item["sha256"] for item in receipt["files"] if item["role"] == "stl"}
        if len(parts) + quantity * len(files) > _MAX_PARTS:
            raise ValueError("a repeat-print order may contain up to 256 parts")
        rail = record["snapshot"]["model"]["rails"]
        if not rail.get("integral"):
            rail_mm += quantity * (rail["left_gauge_line_mm"] + rail["right_gauge_line_mm"])
        connectors += quantity * sum(joint["connector"]["style"] != "none" for joint in manifest["joints"])
        selections.append({"asset_id": record["asset_id"], "revision": record["revision"], "name": record["name"],
                           "package_id": receipt["package_id"], "quantity": quantity,
                           "joints": manifest["joints"]})
        for part_id, digest in files.items():
            if digest not in meshes:
                try:
                    mesh = load_flat_stl(catalog.blobs.read(digest))
                except ValueError as error:
                    raise ValueError(f"{record['name']} revision {record['revision']}, part {part_id}: {error}") from error
                meshes[digest] = mesh, _orientations(mesh, bed, allowance_mm)
            mesh, poses = meshes[digest]
            volume_mm3 += mesh.volume * quantity
            for copy in range(1, quantity + 1):
                identifier = f"{line:03}-{copy:03}-{part_id}"
                orientations[identifier] = poses
                parts.append({"part_id": identifier, "source_part_id": part_id, "sha256": digest,
                              "selection": line, "copy": copy})
    plates = pack_orientations(orientations, bed)
    estimates = {
        "plate_count": len(plates), "solid_volume_mm3": float(volume_mm3),
        "solid_equivalent_filament_m": float(volume_mm3 / (pi * (filament_diameter_mm / 2)**2) / 1000),
        "rail_gauge_line_length_mm": rail_mm, "connector_pairs": connectors,
    }
    plan = {"schema": "railwaffle.print-order/1", "bed": asdict(bed), "material": material,
            "allowance_mm": float(allowance_mm), "filament_diameter_mm": float(filament_diameter_mm),
            "selections": selections, "parts": parts, "plates": [asdict(plate) for plate in plates], "estimates": estimates}
    if use_inventory:
        plan["inventory"] = inventory
    plan["order_id"] = _hash(_json(plan))
    return plan, {part["part_id"]: meshes[part["sha256"]][0] for part in parts}


def _write_plate(path: Path, placements: list, meshes: dict) -> None:
    import numpy as np
    import trimesh

    solids = []
    for pose in placements:
        mesh = meshes[pose["part_id"]].copy()
        rotation = trimesh.transformations.rotation_matrix(radians(pose["rotation_deg"]), (0, 0, 1))
        rotation[:2, 3] = pose["translation_mm"]
        mesh.apply_transform(rotation)
        solids.append(mesh)
    combined = trimesh.util.concatenate(solids)
    combined.export(path)
    verified = load_flat_stl(path.read_bytes())
    if (not np.allclose(verified.bounds, combined.bounds, atol=0.01, rtol=0)
        or not np.isclose(verified.volume, combined.volume, rtol=0.005)
        or verified.body_count != combined.body_count):
        raise ValueError(f"{path.name} failed reopened bounds, volume, or part-count verification")


def _existing(package: Path, expected: dict, filenames: set[str]) -> dict:
    if package.is_symlink() or package.is_junction() or not package.is_dir():
        raise ValueError("conflicting repeat-print package path")
    if {path.name for path in package.iterdir()} != filenames | {"print-order.json"}:
        raise ValueError("conflicting repeat-print package contents")
    for name in filenames | {"print-order.json"}:
        file = package / name
        if file.is_symlink() or not file.is_file():
            raise ValueError("invalid repeat-print package file")
    manifest = json.loads((package / "print-order.json").read_bytes())
    files = manifest.pop("files")
    if _json(manifest) != _json(expected) or {item["file"] for item in files} != filenames or len(files) != len(filenames):
        raise ValueError("repeat-print package manifest differs")
    for item in files:
        if _hash((package / item["file"]).read_bytes()) != item["sha256"]:
            raise ValueError(f"corrupt repeat-print package file {item['file']}")
    return dict(manifest, files=files)


def export(plan: dict, meshes: dict, target: Path) -> dict:
    package = target / f"rw_repeat_{plan['order_id']}"
    plate_files = {f"plate-{plate['plate_index'] + 1:03}.stl": plate for plate in plan["plates"]}
    filenames = {*plate_files, "PRINT.md"}

    def reuse():
        return {"package_dir": str(package), "manifest": _existing(package, plan, filenames), "reused": True}

    if package.exists() or package.is_symlink():
        return reuse()
    with TemporaryDirectory(prefix=".rw-repeat-", dir=target) as staging:
        folder = Path(staging) / "package"
        folder.mkdir()
        for filename, plate in plate_files.items():
            _write_plate(folder / filename, plate["placements"], meshes)
        (folder / "PRINT.md").write_text(
            "# Repeat-print order\n\nImport one numbered STL per slicer plate. Keep the saved flat orientation "
            "and disable slicer supports. The STL preserves the relative positions of all parts on its plate.\n\n"
            "The manifest records placements, saved sources, joints, and estimates. Solid-equivalent filament "
            "assumes a solid fill and excludes waste. Gauge-line rail length excludes cutting allowance. "
            "Use the slicer for actual filament and time estimates.\n", encoding="utf-8",
        )
        files = [{"file": name, "sha256": _hash((folder / name).read_bytes())} for name in sorted(filenames)]
        manifest = dict(plan, files=files)
        (folder / "print-order.json").write_bytes(_json(manifest))
        for delay in (0.025, 0.05, 0.1, 0.2, 0.4, None):
            try:
                folder.rename(package)
                break
            except OSError as error:
                if package.exists() or package.is_symlink():
                    return reuse()
                if delay is None or getattr(error, "winerror", None) != 5:
                    raise
                sleep(delay)
    return {"package_dir": str(package), "manifest": manifest, "reused": False}
