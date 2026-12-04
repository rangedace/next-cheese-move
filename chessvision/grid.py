"""Locate a digital checkerboard among screenshot panels at bounded resolution."""

import numpy as np
from PIL import Image


def locate(image: Image.Image) -> tuple[int, int, int, int] | None:
    thumb = image.convert("RGB")
    thumb.thumbnail((560, 560))
    pixels = np.asarray(thumb, dtype=np.int16)
    h, w = pixels.shape[:2]
    # Long periodic transitions survive averaging across ranks and files.
    vertical = np.abs(np.diff(pixels, axis=1)).mean(axis=(0, 2))
    horizontal = np.abs(np.diff(pixels, axis=0)).mean(axis=(1, 2))

    def best_origin(edges, side):
        offsets = np.rint(np.arange(1, 8) * side / 8).astype(int) - 1
        length = len(edges) + 2 - side
        scores = sum(edges[o : o + length] for o in offsets) / 7
        origin = int(np.argmax(scores))
        return scores[origin], origin

    candidates = []
    for side in range(max(48, min(w, h) // 5), min(w, h) + 1):
        a, x = best_origin(vertical, side)
        b, y = best_origin(horizontal, side)
        candidates.append((min(a, b), x, y, side))
    best = None
    quality = 0.0
    for strength, origin_x, origin_y, side in sorted(candidates, reverse=True)[:12]:
        if strength < 3:
            break
        offsets = ((np.arange(8) + 0.86) * side / 8).astype(int)
        parity = np.indices((8, 8)).sum(axis=0) % 2
        # The strongest seven edges may include the edge of an adjacent panel.
        # Compare neighbouring alignments using the colors of all 64 squares.
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                x = origin_x + round(dx * side / 8)
                y = origin_y + round(dy * side / 8)
                if x < 0 or y < 0 or x + side > w or y + side > h:
                    continue
                samples = pixels[np.ix_(y + offsets, x + offsets)]
                groups = [samples[parity == i] for i in (0, 1)]
                centers = [np.median(g, axis=0) for g in groups]
                contrast = np.abs(centers[0] - centers[1]).mean()
                if contrast < 10:
                    continue
                agreement = min(
                    np.mean(np.abs(group - center).mean(axis=1) < contrast * 0.45)
                    for group, center in zip(groups, centers)
                )
                score = agreement**6 * strength
                if agreement >= 0.85 and score > quality:
                    quality = score
                    best = (
                        round(x * image.width / w),
                        round(y * image.height / h),
                        round((x + side) * image.width / w),
                        round((y + side) * image.height / h),
                    )
    return best
