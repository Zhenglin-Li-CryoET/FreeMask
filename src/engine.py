"""Arrays are indexed ZYX. Brush positions and sampling are XYZ."""
import numpy as np
from scipy import ndimage as ndi


def neighborhood(shape, center, radius, step):
    c = np.asarray(center)[::-1]
    spacing = np.asarray(step)[::-1]
    low = np.maximum(0, np.ceil(c - radius / spacing).astype(int))
    high = np.minimum(shape, np.floor(c + radius / spacing).astype(int) + 1)
    if np.any(high <= low):
        return None, None
    box = tuple(slice(a, b) for a, b in zip(low, high))
    axes = np.ogrid[box]
    d2 = sum(((a - p) * s) ** 2 for a, p, s in zip(axes, c, spacing))
    return box, d2 / radius**2


def stroke(array, start, end, radius, step, value):
    # Exact swept sphere. Bound temporary arrays for long diagonal strokes.
    spacing = np.asarray(step)[::-1]
    a, b = np.asarray(start)[::-1], np.asarray(end)[::-1]
    count = max(1, int(np.ceil(np.linalg.norm((b - a) * spacing) / radius)))
    for i in range(count):
        p = a + (b - a) * (i / count)
        q = a + (b - a) * ((i + 1) / count)
        low = np.maximum(0, np.floor(np.minimum(p, q) - radius / spacing).astype(int))
        high = np.minimum(array.shape, np.ceil(np.maximum(p, q) + radius / spacing).astype(int) + 1)
        if np.any(high <= low):
            continue
        box = tuple(slice(x, y) for x, y in zip(low, high))
        offsets = [(axis - c) * s for axis, c, s in zip(np.ogrid[box], p, spacing)]
        vector = (q - p) * spacing
        norm2 = vector @ vector
        t = np.clip(sum(x * v for x, v in zip(offsets, vector)) / norm2, 0, 1) if norm2 else 0
        dist2 = sum((x - t * v)**2 for x, v in zip(offsets, vector))
        array[box][dist2 <= radius**2 * (1 + 1e-12)] = value


def pull(array, center, delta, radius, step):
    """Inverse warp with compact support. Keep fractional values between moves."""
    box, d = neighborhood(array.shape, center, radius, step)
    if box is None:
        return
    coords = np.mgrid[box].astype(np.float32)
    weight = np.maximum(1 - d, 0)**2
    for axis, shift in zip(coords, delta[::-1]):
        axis -= weight * shift
    array[box] = ndi.map_coordinates(array, coords, order=1, mode="grid-constant")


def select(region, density, threshold, mode):
    chosen = region >= 0.5
    if mode != "all":
        chosen &= np.isfinite(density)
        chosen &= density >= threshold if mode == "inside" else density < threshold
    return chosen


def lowpass_sigma(resolution, step):
    """Gaussian with half-amplitude at 1/resolution, in ZYX samples."""
    width = resolution * np.sqrt(2 * np.log(2)) / (2 * np.pi)
    return width / np.asarray(step, dtype=float)[::-1]


def finish(field, sigma, extend, soft, limit=None, lowpass=0, step=(1, 1, 1)):
    """RELION-style distances in pixels, measured from foreground voxel centers."""
    if sigma:
        field = ndi.gaussian_filter(field.astype(np.float32), sigma, mode="constant")
    solid = field >= 0.5
    if extend < 0:
        padded = np.pad(solid, 1)
        solid = ndi.distance_transform_edt(padded)[1:-1, 1:-1, 1:-1] > -extend
        extend = 0
    if not solid.any():
        raise ValueError("Empty mask. Check selection, smoothing and erosion.")
    if extend or soft:
        distance = ndi.distance_transform_edt(~solid)
        if soft:
            t = np.clip((distance - extend) / soft, 0, 1)
            out = (0.5 + 0.5 * np.cos(np.pi * t)).astype(np.float32)
        else:
            out = (distance <= extend).astype(np.float32)
    else:
        out = solid.astype(np.float32)
    if lowpass > 0:
        out = ndi.gaussian_filter(out, lowpass_sigma(lowpass, step), mode="constant")
    if limit is not None:
        out[~limit] = 0
    if not out.any():
        raise ValueError("Clipping removed the entire mask.")
    return out



def render(field, sigma, extend, soft, limit, lowpass, step):
    """Process a padded box, returning its location and full-resolution values."""
    boxes = ndi.find_objects(field > 0, max_label=1)
    if not boxes or boxes[0] is None:
        raise ValueError("Empty selection. Paint a region or adjust the threshold.")
    # Include both Gaussian kernels and the complete distance ramp.
    margin = np.ceil(4 * sigma + max(extend, 0) + soft
                     + 4 * lowpass_sigma(lowpass, step)).astype(int) + 2
    box = tuple(slice(max(0, part.start - pad), min(size, part.stop + pad))
                for part, pad, size in zip(boxes[0], margin, field.shape))
    clip = None if limit is None else limit[box]
    return box, finish(field[box], sigma, extend, soft, clip, lowpass, step)
