"""Draws the vapour of the propellant vents: FX/vapour_puffs.dds, for ModuleVaporVent (2026-12-26).
Cold propellant leaves the vents as a white, lumpy cloud, like a cauliflower. The picture has 4 rows of 16 small pictures. A row is one puff of
that cloud, and from left to right it thins out and falls apart. Every puff is a real little volume of vapour, made of our own noise with a fixed
seed (the same file comes out every time), lit from above through itself: its lumps are bright on top and greyer below, so the game shows depth.
    python vapour_puffs.py [out folder] [png]        (numpy and Pillow; default ../../FX; png = also as a picture to look at)"""
import os, sys
import numpy as np
from multiprocessing import Pool
from PIL import Image
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
N = 128; STEPS = 16; ROWS = 4; SEED = 1226


def lumps(cells, R):
    """noise of round lumps in space: 1 in the middle of a lump, 0 in the creases between them"""
    c = N / float(cells); d = np.full((N, N, N), 9e9, np.float32); g = np.arange(N, dtype=np.float32) + .5
    for i in range(-1, cells + 1):
        for j in range(-1, cells + 1):
            for k in range(-1, cells + 1):
                p = (np.array((i, j, k)) + R.rand(3)) * c; a = np.maximum(0, (p - 1.25 * c).astype(int)); b = np.minimum(N, (p + 1.25 * c).astype(int) + 1)
                if (a >= b).any(): continue
                x, y, z = [(g[a[q]:b[q]] - p[q]) ** 2 for q in range(3)]; w = d[a[0]:b[0], a[1]:b[1], a[2]:b[2]]; np.minimum(w, x[:, None, None] + y[None, :, None] + z[None, None, :], out=w)
    return 1 - np.clip(np.sqrt(d) / c, 0, 1)


def puff(row):
    """one puff, 16 steps: (grey, alpha) pictures. Axes of the volume: down, right, away from the eye"""
    R = np.random.RandomState(SEED + row); w3, w6, w12, w24 = lumps(3, R), lumps(6, R), lumps(12, R), lumps(24, R); q = (np.arange(N, dtype=np.float32) + .5) / N * 2 - 1
    r = np.sqrt(q[:, None, None] ** 2 + q[None, :, None] ** 2 + q[None, None, :] ** 2); lump = .66 * (w3 - .52) + .34 * (w6 - .52) + .15 * (w12 - .52) + .06 * (w24 - .52); fold = np.clip(.55 * w6 + .45 * w12, 0, 1); out = []
    for k in range(STEPS):
        t = k / (STEPS - 1.); f = 1 - r / (.86 + .12 * t) + lump * (.75 + .55 * t); lo = .16 + .24 * t; d = np.clip((f - lo) / (.30 + .24 * t), 0, 1) * np.clip((1 - r) / .12, 0, 1)
        tau = d * (.17 * (1 - t) ** 1.5 + .030); through = np.cumsum(tau, axis=2); shade = np.exp(-.22 * (np.cumsum(tau, axis=0) - tau)); a = (1 - np.exp(-tau)) * np.exp(-(through - tau)); A = a.sum(axis=2)
        L = (.60 + .40 * shade) * (.80 + .20 * np.clip(fold * 1.6, 0, 1)); C = (a * L).sum(axis=2)
        out.append((grey(C, A), A))
    return out


def blur(x, s): i = np.arange(N, dtype=np.float32); k = np.exp(-.5 * ((i[:, None] - i[None, :]) / s) ** 2); k /= k.sum(axis=1, keepdims=True); return k.dot(x).dot(k.T)


def grey(c, a):
    """the grey of the seen vapour, spread a little over its edge, so that no dark rim shows"""
    w = (a > .02).astype(np.float32); g = np.where(w > 0, c / np.maximum(a, 1e-4), 0); s = 3.
    while s < 40: n = blur(w, s); m = (w == 0) & (n > .02); g = np.where(m, blur(g * w, s) / np.maximum(n, 1e-4), g); w = np.where(m, 1, w); s *= 1.8
    return np.where(w > 0, g, .9)


if __name__ == '__main__':
    arg = [x for x in sys.argv[1:] if x != 'png']; out = arg[0] if arg else os.path.join(HERE, '..', '..', 'FX'); os.makedirs(out, exist_ok=True); 
    with Pool(ROWS) as pool: rows = pool.map(puff, range(ROWS))
    A = np.vstack([np.hstack([a for c, a in row]) for row in rows]); G = np.vstack([np.hstack([g for g, a in row]) for row in rows]); G = np.clip(G / np.percentile(G[A > .5], 98), 0, 1)
    x = np.ones(A.shape + (4,), np.float32); x[..., 0] = G * .985; x[..., 1] = G * .992 + .003; x[..., 2] = np.clip(G * .98 + .02, 0, 1); x[..., 3] = np.clip(A, 0, 1)          # the shaded side a touch bluer: it is lit by the sky
    if 'png' in sys.argv: Image.fromarray((x * 255 + .5).astype(np.uint8), 'RGBA').save(os.path.join(out, 'vapour_puffs.png'))
    try:
        import png2dds
        print('vapour_puffs', png2dds.convert(None, os.path.join(out, 'vapour_puffs.dds'), normal=False, force_alpha=True, exact=x[::-1]))                                      # DDS rows go bottom-up
    except ImportError: print('no png2dds here')
