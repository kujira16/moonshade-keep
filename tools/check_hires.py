"""高精細版（1ドットを3×3に細かくした絵）が試作版のデザインを保っているか調べる。

    python3 tools/check_hires.py                 # assets/ の絵を全部調べる
    python3 tools/check_hires.py --only bat ghost
    python3 tools/check_hires.py --dir some/dir  # 別のフォルダの絵を調べる

比べる相手は docs/reference/prototype/<名前>.png（試作版の絵そのもの）。
1つでも NG があれば終了コード 1。
"""
import argparse
import os
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PROTO = os.path.join(HERE, "..", "docs", "reference", "prototype")
SCALE = 3
GREEN = [(155, 188, 15), (139, 172, 15), (48, 98, 48), (15, 56, 15)]
HEAD_ROWS = 6 * SCALE   # 主人公の帽子と顔。歩き4コマで立ち絵と同じにする
FRAME_W = {"t_window": 16, "candle": 8, "heart": 8, "gem": 8, "bone": 8, "fireball": 8, "orb": 8, "spark": 8}
MIN_SHAPE = 0.75        # 形の重なり（1.0 = 試作版と同じ輪郭）
MIN_TONE = 0.60         # 明暗の配置の一致
MIN_DETAIL = 0.15       # 3×3 の中に描き込みがあるマスの割合（単純な拡大だと 0）
MIN_DETAIL_TILE = 0.10  # 背景タイルは控えめでよい
MAX_STRAY = 0.02        # 上下左右に同じ色がない、孤立した点の割合


def load(path):
    """(色番号の配列, 4色以外のドット数)。0=透明、1=一番明るい … 4=一番暗い"""
    a = np.array(Image.open(path).convert("RGBA")).astype(int)
    out, clear = np.zeros(a.shape[:2], int), a[..., 3] == 0
    known = clear.copy()
    for i, rgb in enumerate(GREEN, 1):
        hit = (a[..., :3] == rgb).all(-1) & (a[..., 3] == 255)
        out[hit] = i
        known |= hit
    return out, int((~known).sum())


def stray_ratio(f):
    p = np.pad(f, 1, constant_values=-1)
    c = p[1:-1, 1:-1]
    same = (p[:-2, 1:-1] == c) | (p[2:, 1:-1] == c) | (p[1:-1, :-2] == c) | (p[1:-1, 2:] == c)
    return ((c > 0) & ~same).sum() / max(1, (c > 0).sum())


def check(name, folder):
    base, _ = load(os.path.join(PROTO, name + ".png"))
    path = os.path.join(folder, name + ".png")
    if not os.path.exists(path):
        return ["ファイルがない"], ""
    art, bad = load(path)
    want = np.kron(base, np.ones((SCALE, SCALE), int))
    if art.shape != want.shape:
        return [f"サイズが {art.shape[1]}x{art.shape[0]}（正しくは {want.shape[1]}x{want.shape[0]}）"], ""
    ng = [f"4色と透明以外のドットが {bad} 個"] if bad else []
    fw = FRAME_W.get(name, 8 if name.startswith("t_") else 16) * SCALE
    worst = [1.0, 1.0, 1.0, 0.0]
    for k in range(art.shape[1] // fw):
        a, w = art[:, k * fw:(k + 1) * fw], want[:, k * fw:(k + 1) * fw]
        both = (a > 0) & (w > 0)
        shape = both.sum() / max(1, ((a > 0) | (w > 0)).sum())
        # 明るい2色 / 暗い2色 の配置を比べる
        tone = ((a <= 2) == (w <= 2))[both].mean() if both.any() else 0
        cells = a.reshape(a.shape[0] // SCALE, SCALE, fw // SCALE, SCALE).swapaxes(1, 2).reshape(-1, SCALE * SCALE)
        used = cells[(cells > 0).any(1)]
        detail = (used != used[:, :1]).any(1).mean() if len(used) else 0
        worst = [min(worst[0], shape), min(worst[1], tone), min(worst[2], detail), max(worst[3], stray_ratio(a))]
    for value, limit, text in ((worst[0], MIN_SHAPE, "形が試作版から離れている"), (worst[1], MIN_TONE, "明暗の配置が試作版と違う"),
                               (worst[2], MIN_DETAIL_TILE if name.startswith("t_") else MIN_DETAIL, "描き込みが足りない（ただの拡大に近い）")):
        if value < limit:
            ng.append(text)
    if worst[3] > MAX_STRAY:
        ng.append("孤立した点が多い（ざらつき）")
    if name == "player_walk":
        idle_path = os.path.join(folder, "player_idle.png")
        idle = load(idle_path)[0] if os.path.exists(idle_path) else None
        if idle is None or idle.shape[1] != fw or any(
                (art[:HEAD_ROWS, k * fw:(k + 1) * fw] != idle[:HEAD_ROWS]).any() for k in range(art.shape[1] // fw)):
            ng.append("歩きの頭が立ち絵とそろっていない")
    return ng, "形 %.2f  明暗 %.2f  描き込み %.2f  孤立点 %.3f" % tuple(worst)


def main():
    names = sorted(f[:-4] for f in os.listdir(PROTO) if f.endswith(".png"))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=os.path.join(HERE, "..", "assets"))
    ap.add_argument("--only", nargs="+", choices=names)
    args = ap.parse_args()
    failed = 0
    for name in args.only or names:
        ng, info = check(name, args.dir)
        failed += bool(ng)
        print(f"{'NG' if ng else 'OK'}  {name:18}{info}{'  ← ' + '、'.join(ng) if ng else ''}")
    print(f"\n{failed} 個 NG" if failed else "\nすべて OK")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
