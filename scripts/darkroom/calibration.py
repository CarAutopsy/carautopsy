"""Normalization pipeline and true-scale calibration contract (OPTICS v0.1, PR #297).

Code + synthetic tests only. This module must not be batch-run on real photographs before
owner approval: ``normalize_image`` refuses any input that does not carry an explicit owner
APPROVE decision bound to the asset's SHA-256.

Conventions
- Uniform scaling only (one factor for x and y). No stretch, no enlargement beyond native.
- One common px/mm across every compared vehicle.
- LEFT/RIGHT (side) views calibrate to body length; FRONT/REAR calibrate to body width with an
  explicit mirror convention ("excluding_mirrors" or "including_mirrors"); three-quarter views
  are DISPLAY_ONLY and never metric. Mirrored (flipped) images are rejected.
- Secondary dimension (height) must agree within 2 % relative error, observed error recorded.
"""
from __future__ import annotations

from dataclasses import dataclass

SIDE_VIEWS = {"LEFT", "RIGHT"}
END_VIEWS = {"FRONT", "REAR"}
THREE_QUARTER = {"FRONT_LEFT", "FRONT_RIGHT", "REAR_LEFT", "REAR_RIGHT"}
TOLERANCE = 0.02
MASTER = (2400, 1600)
DERIVATIVES = ((1600, 1067), (1200, 800), (600, 400))
MIRROR_CONVENTIONS = {"excluding_mirrors", "including_mirrors"}


class CalibrationError(ValueError):
    pass


@dataclass(frozen=True)
class Dimensions:
    length_mm: float | None
    width_mm: float | None  # body width under the stated convention
    height_mm: float | None
    width_convention: str | None = None
    source: str = "unknown"

    def __post_init__(self):
        for name in ("length_mm", "width_mm", "height_mm"):
            v = getattr(self, name)
            if v is not None and not v > 0:
                raise CalibrationError(f"NON_POSITIVE_DIMENSION:{name}")


@dataclass(frozen=True)
class Bounds:
    """Vehicle silhouette pixel bounds in the source image (left, top, right, bottom; exclusive)."""
    left: int
    top: int
    right: int
    bottom: int

    def validate(self, img_w: int, img_h: int) -> None:
        if not (0 <= self.left < self.right <= img_w and 0 <= self.top < self.bottom <= img_h):
            raise CalibrationError("INVALID_BOUNDS")

    @property
    def w(self) -> int:
        return self.right - self.left

    @property
    def h(self) -> int:
        return self.bottom - self.top


def fit_uniform(src_w: int, src_h: int, canvas_w: int, canvas_h: int, allow_upscale: bool = False) -> dict:
    if min(src_w, src_h, canvas_w, canvas_h) <= 0:
        raise CalibrationError("INVALID_SIZE")
    s = min(canvas_w / src_w, canvas_h / src_h)
    limited = s > 1 and not allow_upscale
    if limited:
        s = 1.0
    out_w, out_h = round(src_w * s), round(src_h * s)
    return {"scale": s, "width": out_w, "height": out_h, "pad_x": (canvas_w - out_w) // 2,
            "pad_y": (canvas_h - out_h) // 2, "limited_resolution": limited}


def metric_axis(view: str, dims: Dimensions, mirror_convention: str | None = None) -> tuple[str, float]:
    if view in THREE_QUARTER:
        raise CalibrationError("DISPLAY_ONLY_THREE_QUARTER")
    if view in SIDE_VIEWS:
        if dims.length_mm is None:
            raise CalibrationError("MISSING_DIMENSION:length")
        return "length", float(dims.length_mm)
    if view in END_VIEWS:
        if mirror_convention not in MIRROR_CONVENTIONS:
            raise CalibrationError("MIRROR_CONVENTION_REQUIRED")
        if dims.width_mm is None:
            raise CalibrationError("MISSING_DIMENSION:width")
        if dims.width_convention != mirror_convention:
            raise CalibrationError("MIRROR_CONVENTION_MISMATCH")
        return "width", float(dims.width_mm)
    raise CalibrationError(f"UNSUPPORTED_VIEW:{view}")


def common_px_per_mm(vehicles: list[Dimensions], view: str, avail_w: int, avail_h: int,
                     mirror_convention: str | None = None) -> float:
    """One scale for all compared vehicles: s = min(avail_w/max horizontal mm, avail_h/max height mm).

    FRONT/REAR comparisons need one explicit mirror convention shared by every vehicle."""
    if not vehicles:
        raise CalibrationError("NO_VEHICLES")
    if avail_w <= 0 or avail_h <= 0:
        raise CalibrationError("INVALID_SIZE")
    horiz = [metric_axis(view, d, mirror_convention)[1] for d in vehicles]
    heights = [d.height_mm for d in vehicles]
    if any(h is None for h in heights):
        raise CalibrationError("MISSING_DIMENSION:height")
    return min(avail_w / max(horiz), avail_h / max(heights))


def calibrate(view: str, dims: Dimensions, bounds: Bounds, img_w: int, img_h: int, px_per_mm: float, *,
              mirrored: bool = False, mirror_convention: str | None = None) -> dict:
    """Return the uniform resize factor that maps this photo onto the common px/mm."""
    if mirrored:
        raise CalibrationError("MIRRORED_IMAGE_REJECTED")
    bounds.validate(img_w, img_h)
    axis, mm = metric_axis(view, dims, mirror_convention)
    k = px_per_mm * mm / bounds.w  # uniform factor applied to both axes
    if k > 1.0:
        raise CalibrationError(f"UPSCALE_REQUIRED:{k:.3f} (source resolution too low for this common scale)")
    out = {"view": view, "axis": axis, "axis_mm": mm, "factor": k, "target_extent_px": px_per_mm * mm,
           "label": "calibrated approximate scale"}
    if dims.height_mm is None:
        raise CalibrationError("MISSING_DIMENSION:height (secondary 2% check is mandatory)")
    expected_h = px_per_mm * dims.height_mm
    if expected_h:
        observed_h = bounds.h * k
        err = abs(observed_h - expected_h) / expected_h
        out["secondary_relative_error"] = round(err, 5)
        if err > TOLERANCE:
            raise CalibrationError(f"SECONDARY_TOLERANCE_EXCEEDED:{err:.4f}")
    return out


def place_on_canvas(img, cal: dict, bounds: Bounds, canvas=MASTER, baseline_px: int | None = None):
    """Uniformly scale (Pillow) and paste so the tyre-ground line sits on a common baseline."""
    from PIL import Image  # local import: optional dependency

    k = cal["factor"]
    new = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
    cw, ch = canvas
    baseline = baseline_px if baseline_px is not None else ch - 40
    x = round(cw / 2 - (bounds.left + bounds.w / 2) * k)
    y = round(baseline - bounds.bottom * k)
    if x + bounds.left * k < 0 or x + bounds.right * k > cw or y + bounds.top * k < 0 or baseline > ch:
        raise CalibrationError("VEHICLE_DOES_NOT_FIT_CANVAS")
    out = Image.new("RGBA", canvas, (0, 0, 0, 0))
    out.paste(new.convert("RGBA"), (x, y))
    return out, {"offset": (x, y), "scaled_size": new.size}


def normalize_image(data: bytes, *, decisions: dict, canvas=MASTER):
    """Fit an approved image into the master canvas with transparent padding (uniform scale).

    The SHA-256 is computed here from the actual bytes, so an approval cannot be applied to other bytes."""
    import hashlib
    import io

    asset_sha256 = hashlib.sha256(data).hexdigest()
    d = decisions.get(asset_sha256)
    if not d or d.get("decision") not in {"APPROVE", "APPROVE_DISPLAY_ONLY", "APPROVE_CALIBRATION_CANDIDATE"} \
            or d.get("sha256") != asset_sha256:
        raise PermissionError("OWNER_APPROVAL_REQUIRED")
    from PIL import Image

    img = Image.open(io.BytesIO(data))
    f = fit_uniform(img.width, img.height, *canvas)
    out = Image.new("RGBA", canvas, (0, 0, 0, 0))
    out.paste(img.convert("RGBA").resize((f["width"], f["height"]), Image.LANCZOS), (f["pad_x"], f["pad_y"]))
    return out, f


def composite_white(rgba):
    from PIL import Image

    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[3])
    return bg
