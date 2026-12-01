import base64
import hashlib
from io import BytesIO

import pypdfium2 as pdfium
import pytest
from PIL import Image

from test_layout_rpc import call, result, snapshot


def raster(kind):
    stream = BytesIO()
    page = Image.new("RGB", (64, 32), "red")
    if kind == "TIFF":
        page.save(stream, kind, save_all=True, append_images=[Image.new("RGB", (32, 64), "blue")])
    else:
        page.save(stream, kind)
    return stream.getvalue()


def pdf():
    stream = BytesIO()
    with pdfium.PdfDocument.new() as document:
        for width, height in [(64, 32), (32, 64)]:
            document.new_page(width, height).close()
        document.save(stream)
    return stream.getvalue()


@pytest.mark.parametrize(("filename", "source", "pages", "media"), [
    ("plan.png", lambda: raster("PNG"), 1, "png"),
    ("plan.jpg", lambda: raster("JPEG"), 1, "png"),
    ("plan.tiff", lambda: raster("TIFF"), 2, "png"),
    ("plan.svg", lambda: b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 32"/>', 1, "svg+xml"),
    ("plan.pdf", pdf, 2, "png"),
])
def test_import_renders_each_format_and_keeps_original(tmp_path, monkeypatch, filename, source, pages, media):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    raw = source()
    imported = result("layout.reference_import", filename=filename, content=base64.b64encode(raw).decode())
    sha = hashlib.sha256(raw).hexdigest()
    assert imported["sha256"] == sha
    assert (tmp_path / ".railwaffle" / "layout-references" / sha).read_bytes() == raw
    assert imported["preview"]["pages"] == pages
    assert imported["preview"]["url"].startswith(f"data:image/{media};base64,")
    if pages == 2:
        preview = result("layout.reference_view", filename=filename, sha256=sha, page=2)
        with Image.open(BytesIO(base64.b64decode(preview["url"].split(",", 1)[1]))) as image:
            assert image.height == 2 * image.width
    assert not call("layout.reference_view", filename=filename, sha256=sha, page=pages + 1)["ok"]


def test_reference_only_snapshot_requires_managed_source(tmp_path, monkeypatch):
    monkeypatch.setenv("RW_PROJECT_ROOT", str(tmp_path))
    assert not call("layout.reference_import", filename="fake.png", content="ZW1wdHk=")["ok"]
    png = base64.b64encode(raster("PNG")).decode()
    imported = result("layout.reference_import", filename="plan.png", content=png)
    reference = {"filename": "plan.png", "sha256": imported["sha256"], "page": 1, "width_mm": 400,
                 "x_mm": -50, "top_mm": 80, "opacity": 35, "mode": "overlay"}
    original = snapshot()
    layout = dict(original, pieces=[], reference=reference,
                  elevation=dict(original["elevation"], locked={}, curveOverrides={}))
    saved = result("layout.save", name="Reference only", snapshot=layout)
    assert result("layout.get", layout_id=saved["layout_id"])["snapshot"] == layout
    assert not call("layout.save", name="Invalid source", snapshot=dict(layout, reference=dict(reference, sha256="0" * 64)))["ok"]
    assert not call("layout.save", name="Invalid scale", snapshot=dict(layout, reference=dict(reference, width_mm=0)))["ok"]
    assert not call("layout.save", name="Invalid page", snapshot=dict(layout, reference=dict(reference, page=2)))["ok"]

    calibration = {"points": [[0.2, 0.4], [0.7, 0.4]], "distance_mm": 200, "ratio": 0.5}
    calibrated = dict(layout, reference=dict(reference, calibration=calibration))
    record = result("layout.save", name="Calibrated reference", snapshot=calibrated)
    assert result("layout.get", layout_id=record["layout_id"])["snapshot"] == calibrated
    for invalid in (dict(calibration, distance_mm=201), dict(calibration, points=[[1.01, 0], [0.5, 0]]),
                    dict(calibration, points=[[0, 0], [0, 0]]), None):
        proposed = dict(layout, reference=dict(reference, calibration=invalid))
        assert not call("layout.save", name="Invalid calibration", snapshot=proposed)["ok"]
