"""Rebuild the 3x sprites from local image edits. No network access required."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from check_hires import FRAME_W, GREEN, HEAD_ROWS, PROTO, load

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SOURCE = ASSETS / "source" / "hires"
RAW = SOURCE / "raw"
COLORS = np.array([(255, 0, 255), (255, 255, 255), (170, 170, 170),
                   (85, 85, 85), (0, 0, 0)], dtype=np.int32)
PALETTE = np.array([(0, 0, 0, 0), *(rgb + (255,) for rgb in GREEN)], dtype=np.uint8)


def prototype(name):
    small, bad = load(Path(PROTO) / (name + ".png"))
    if bad:
        raise ValueError(f"Unknown colors in prototype {name}")
    width = FRAME_W.get(name, 8 if name.startswith("t_") else 16)
    return np.split(np.repeat(np.repeat(small, 3, axis=0), 3, axis=1), small.shape[1] // width, axis=1)


def sample(path, target):
    """Find the best grid origin. Integral histograms count votes at every offset."""
    with Image.open(path) as image:
        if image.width != image.height:
            raise ValueError(f"Expected square input: {path}")
        scale = image.width / 1024
        rgb = np.asarray(image.convert("RGB"), dtype=np.int32)
    distance = np.full(rgb.shape[:2], 1_000_000, dtype=np.int32)
    nearest = np.zeros(rgb.shape[:2], dtype=np.uint8)
    for index, color in enumerate(COLORS):
        delta = ((rgb - color) ** 2).sum(axis=2, dtype=np.int32)
        closer = delta < distance
        nearest[closer] = index
        distance[closer] = delta[closer]

    height, width = target.shape
    cell = {(48, 24): 21, (72, 48): 14, (24, 24): 40}.get(target.shape, 20)
    offsets = np.arange(-12, 13)

    def bounds(count):
        start = (1024 - count * cell) / 2 + offsets[:, None] + cell * np.arange(count)
        # Include pixel centers in the central half of each logical square.
        return [np.clip(np.ceil((start + part * cell) * scale - 0.5).astype(int), 0, len(rgb))
                for part in (0.25, 0.75)]

    left, right = bounds(width)
    top, bottom = bounds(height)
    votes = np.zeros((25, 25, height, width), dtype=np.int32)
    result = np.zeros(votes.shape, dtype=np.uint8)
    for index in range(len(COLORS)):
        integral = np.pad(nearest == index, ((1, 0), (1, 0))).cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
        rows = integral[bottom] - integral[top]
        count = (rows[:, :, right] - rows[:, :, left]).transpose(0, 2, 1, 3)
        winner = count > votes
        result[winner] = index
        votes[winner] = count[winner]

    union = np.count_nonzero((result > 0) | (target > 0), axis=(2, 3))
    overlap = np.count_nonzero((result > 0) & (target > 0), axis=(2, 3))
    score = overlap / np.maximum(union, 1)
    # For solid tiles and tied contours prefer the original origin.
    penalty = offsets[:, None] ** 2 + offsets ** 2
    y, x = np.unravel_index(np.argmax(score - 1e-12 * penalty), score.shape)
    return result[y, x].copy()


def assemble(name):
    frames = []
    for index, target in enumerate(prototype(name)):
        key = f"{name}_{index}"
        frame = sample(RAW / f"{key}.png", target)
        # Dots keep the sampled pixels. Digits replace individual shade indices.
        edits = SOURCE / f"{key}.txt"
        if edits.exists():
            lines = edits.read_text(encoding="ascii").splitlines()
            if len(lines) != len(frame) or any(len(line) != frame.shape[1] for line in lines):
                raise ValueError(f"Invalid edit grid in {edits}")
            for y, line in enumerate(lines):
                for x, char in enumerate(line):
                    if char != ".":
                        frame[y, x] = int(char)
        if name == "player_walk":
            idle, _ = load(ASSETS / "player_idle.png")
            frame[:HEAD_ROWS] = idle[:HEAD_ROWS]
        frames.append(frame)
    Image.fromarray(PALETTE[np.hstack(frames)]).save(ASSETS / f"{name}.png")


def compare(names):
    pairs = []
    for name in names:
        before = Image.open(Path(PROTO) / f"{name}.png").convert("RGBA")
        after = Image.open(ASSETS / f"{name}.png").convert("RGBA")
        pairs.append((name, before, after))
    width = max(im.width for _, _, im in pairs) * 4
    sheet = Image.new("RGB", (width * 2 + 64, 50 + sum(im.height * 4 + 36 for _, _, im in pairs)), "#12221d")
    draw = ImageDraw.Draw(sheet)
    for x, label in ((20, "PROTOTYPE  /  12x"), (width + 44, "HD  /  4x")):
        draw.text((x, 12), label, fill="#d4ecaa", font_size=18)
    y = 44
    for name, before, after in pairs:
        draw.text((20, y), name, fill="#b4ceac", font_size=15)
        for x, im, scale in ((20, before, 12), (width + 44, after, 4)):
            zoom = im.resize((im.width * scale, im.height * scale), Image.Resampling.NEAREST)
            sheet.paste(zoom, (x, y + 22), zoom)
        y += after.height * 4 + 36
    sheet.save(ASSETS / "preview" / "prototype_hd.png")


def main():
    names = sorted(p.stem for p in Path(PROTO).glob("*.png"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", choices=names)
    args = parser.parse_args()
    chosen = args.only or names
    for name in sorted(chosen):
        assemble(name)
    if not args.only:
        compare(sorted(names, key=lambda name: (not name.startswith("player_"), name.startswith("t_"), name)))


if __name__ == "__main__":
    main()
