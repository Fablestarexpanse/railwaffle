"""Decode an imported reference for the Workshop without changing the source bytes."""

import base64
import binascii
import math
import re
from contextlib import closing
from io import BytesIO
from pathlib import PurePath
from threading import Lock
from xml.etree import ElementTree

from PIL import Image, ImageOps

MAX_SOURCE_BYTES = 12 * 1024 * 1024
MAX_UPLOAD_BYTES = MAX_SOURCE_BYTES * 4 // 3 + 4096
_MAX_PREVIEW_SIDE = 2400
_RASTER = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".tif": "TIFF", ".tiff": "TIFF"}
_PDF_LOCK = Lock()


def _format(filename):
    if not isinstance(filename, str) or not filename.strip() or len(filename) > 255 or any(c in filename for c in "/\\\x00"):
        raise ValueError("reference needs a file name without a folder path")
    extension = PurePath(filename).suffix.lower()
    if extension not in (*_RASTER, ".svg", ".pdf"):
        raise ValueError("choose a PNG, JPG, TIFF, SVG, or PDF reference")
    return extension


def validate_reference(reference):
    if not isinstance(reference, dict) or reference.keys() - {"calibration"} != {
        "filename", "sha256", "page", "width_mm", "x_mm", "top_mm", "opacity", "mode",
    }:
        raise ValueError("invalid layout reference settings")
    _format(reference["filename"])
    if not isinstance(reference["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", reference["sha256"]):
        raise ValueError("invalid layout reference hash")
    if type(reference["page"]) is not int or reference["page"] < 1:
        raise ValueError("reference page must be a positive integer")
    if not all(type(reference[key]) in (int, float) and math.isfinite(reference[key])
               for key in ("width_mm", "x_mm", "top_mm", "opacity")):
        raise ValueError("reference placement and opacity must be finite")
    if reference["width_mm"] <= 0 or not 0 <= reference["opacity"] <= 100:
        raise ValueError("reference width must be positive and opacity must be 0 to 100 percent")
    if reference["mode"] not in ("original", "overlay", "converted"):
        raise ValueError("reference mode must be Original, Overlay, or Converted")
    if "calibration" in reference:
        _validate_calibration(reference["calibration"], reference["width_mm"])


def _validate_calibration(calibration, width):
    if not isinstance(calibration, dict) or calibration.keys() != {"points", "distance_mm", "ratio"}:
        raise ValueError("invalid reference calibration")
    distance, ratio, points = (calibration[field] for field in ("distance_mm", "ratio", "points"))
    if not all(type(value) in (int, float) and math.isfinite(value) and value > 0 for value in (distance, ratio)):
        raise ValueError("reference calibration needs a positive distance and aspect ratio")
    if not isinstance(points, (list, tuple)) or len(points) != 2 or any(
        not isinstance(point, (list, tuple)) or len(point) != 2
        or not all(type(value) in (int, float) and 0 <= value <= 1 for value in point) for point in points
    ):
        raise ValueError("reference calibration needs two points inside the image")
    (x, y), (end_x, end_y) = points
    span = math.hypot(end_x - x, (end_y - y) * ratio)
    if span <= 1e-9 or not math.isfinite(width * ratio) or not math.isclose(width * span, distance, rel_tol=1e-9):
        raise ValueError("reference calibration distance does not match the saved width and points")


def decode_source(content):
    if not isinstance(content, str) or not 0 < len(content) <= MAX_SOURCE_BYTES * 4 // 3:
        raise ValueError("choose a reference file up to 12 MiB")
    try:
        data = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("reference upload must contain base64 file data") from error
    if not 0 < len(data) <= MAX_SOURCE_BYTES:
        raise ValueError("choose a reference file up to 12 MiB")
    return data


def _page(page, pages):
    if type(page) is not int or not 1 <= page <= pages:
        raise ValueError(f"reference page or frame must be between 1 and {pages}")


def _preview(data, subtype, pages):
    encoded = base64.b64encode(data).decode("ascii")
    return {"url": f"data:image/{subtype};base64,{encoded}", "pages": pages}


def _png(image, pages, ratio):
    stream = BytesIO()
    image.save(stream, "PNG")
    return dict(_preview(stream.getvalue(), "png", pages), ratio=ratio)


def _pdf(data, page, render):
    import pypdfium2 as pdfium

    # PDFium handles, including their cleanup, stay serialized across RPC threads.
    with _PDF_LOCK:
        try:
            with pdfium.PdfDocument(data) as document:
                pages = len(document)
                _page(page, pages)
                if render:
                    with closing(document[page - 1]) as selected:
                        width, height = selected.get_size()
                        if not all(math.isfinite(size) and size > 0 for size in (width, height)):
                            raise ValueError("PDF page has invalid dimensions")
                        scale = min(3, _MAX_PREVIEW_SIDE / max(width, height))
                        with closing(selected.render(scale=scale)) as bitmap:
                            return _png(bitmap.to_pil(), pages, height / width)
        except pdfium.PdfiumError as error:
            raise ValueError("could not render PDF reference; check whether it is readable and unlocked") from error


class _SVGTree(ElementTree.TreeBuilder):
    def doctype(self, name, public_id, system_id):
        raise ValueError("SVG reference must be self-contained and have no document type declaration")


def _svg_ratio(root):
    if root.get("width") and root.get("height"):
        return None  # The browser resolves intrinsic SVG viewport units.
    try:
        _, _, width, height = map(float, re.split(r"[\s,]+", root.get("viewBox", "").strip()))
    except ValueError:
        return None
    if width > 0 and height > 0 and math.isfinite(height / width):
        return height / width
    return None


def preview(data, filename, page=1, *, render=True):
    extension = _format(filename)
    if extension == ".pdf":
        return _pdf(data, page, render)
    if extension == ".svg":
        _page(page, 1)
        try:
            root = ElementTree.fromstring(data, parser=ElementTree.XMLParser(target=_SVGTree()))
        except ElementTree.ParseError as error:
            raise ValueError("could not read SVG reference") from error
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError("could not find an SVG image at the root of the reference")
        return dict(_preview(data, "svg+xml", 1), ratio=_svg_ratio(root)) if render else None
    try:
        with Image.open(BytesIO(data), formats=[_RASTER[extension]]) as source:
            pages = source.n_frames if source.format == "TIFF" else 1
            _page(page, pages)
            source.seek(page - 1)
            if source.width * source.height > 48_000_000:
                raise ValueError("reference frame exceeds 48 megapixels")
            if render:
                image = ImageOps.exif_transpose(source).convert("RGBA")
                ratio = image.height / image.width
                image.thumbnail((_MAX_PREVIEW_SIDE, _MAX_PREVIEW_SIDE), Image.Resampling.LANCZOS)
                return _png(image, pages, ratio)
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError("could not decode the reference image in its stated format") from error
