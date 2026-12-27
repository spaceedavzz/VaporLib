"""Draws the thin jet at the outlet: FX/streaks.dds, for ModuleVaporVent (2026-12-26). Same drawing as the cold gas streaks of Project StarCraft,
also by KAESA. 4 rows of 8 small pictures; from left to right the same streak tears apart. Our own noise with a fixed seed.
    python streaks.py [out folder] [png]        (numpy and Pillow; default ../../FX; png = also as a picture to look at)"""
import os, sys
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
N = 128; Q = 2 * N; STEPS = 8; ROWS = 4; R = np.random.RandomState(1225)      # drawn at twice the size


def grown(g, w, h): return np.asarray(Image.fromarray(g.astype(np.float32), mode='F').resize((w, h), Image.BICUBIC), dtype=np.float32)


def noise(fx, fy, octaves=5, gain=.55, n=Q):
    """clouds of noise, 0..1; fx, fy = how many lumps across and down"""
    s = np.zeros((n, n), np.float32); a = 1.; t = 0.
    for o in range(octaves):
        gx = max(2, int(round(fx * 2 ** o))); gy = max(2, int(round(fy * 2 ** o)))
        if gx > n or gy > n: break
        g = R.rand(gy + 3, gx + 3); k = grown(g, int(n * (gx + 3) / gx), int(n * (gy + 3) / gy)); ox = int(R.rand() * (k.shape[1] - n)); oy = int(R.rand() * (k.shape[0] - n))
        s += a * k[oy:oy + n, ox:ox + n]; t += a; a *= gain
    s /= t; lo, hi = np.percentile(s, [1.5, 98.5]); return np.clip((s - lo) / (hi - lo), 0, 1)


def pulled(img, dx, dy):
    """the picture with every point fetched from a little further away: this makes the curls"""
    n = img.shape[0]; y, x = np.mgrid[0:n, 0:n].astype(np.float32); x = np.clip(x + dx * n, 0, n - 1.001); y = np.clip(y + dy * n, 0, n - 1.001); i = x.astype(int); j = y.astype(int); f = x - i; g = y - j
    return (img[j, i] * (1 - f) + img[j, i + 1] * f) * (1 - g) + (img[j + 1, i] * (1 - f) + img[j + 1, i + 1] * f) * g


def ramp(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


v, u = np.mgrid[0:Q, 0:Q].astype(np.float32); u = (u + .5) / Q * 2 - 1; v = (v + .5) / Q * 2 - 1


def half(a): return a.reshape(N, 2, N, 2).mean(axis=(1, 3))


def puff():
    a = noise(2.4, 2.4, 4); b = noise(2.4, 2.4, 4); big = noise(2.3, 2.3, 4); d0 = noise(4.2, 4.2, 6, .64); fine = noise(10., 10., 4, .6); out = []
    for k in range(STEPS):
        t = k / (STEPS - 1.); d = pulled(d0, (.05 + .12 * t) * (a - .5), (.05 + .12 * t) * (b - .5)); g = pulled(fine, .06 * (b - .5), .06 * (a - .5)); r = np.hypot(u, v) / (.80 + .17 * t); e = np.clip(1 - r, 0, 1)
        f = e + (.18 + .62 * t) * (big - .5) * ramp(0, .5, e) + (.16 + .70 * t) * (d - .5) * ramp(0, .35, e); lo = .05 + .34 * t      # with time the thin places open first
        out.append(half(np.clip(ramp(lo, lo + .50 - .16 * t, f) * (.70 + .30 * d) * (1 - .35 * t * (1 - g)), 0, 1) * ramp(1., .86, np.hypot(u, v))))
    return out


def wisp():
    a = noise(1.8, 2.6, 4); b = noise(1.8, 2.6, 4); s0 = noise(2.0, 7., 5, .62); fine = noise(4., 14., 4, .6); big = noise(2.2, 2.6, 4); out = []
    for k in range(STEPS):
        t = k / (STEPS - 1.); s = pulled(s0, .10 * (a - .5), (.05 + .14 * t) * (b - .5)); g = pulled(fine, .05 * (b - .5), .08 * (a - .5)); wide = .62 + .20 * t + .10 * u * t; y = (v - .22 * t * (a - .5)) / wide; e = np.clip(1 - np.hypot(y, u * 1.02), 0, 1) ** .8
        f = e + (.14 + .55 * t) * (big - .5) * ramp(0, .5, e) + (.22 + .75 * t) * (s - .5) * ramp(0, .35, e); lo = .05 + .32 * t
        out.append(half(np.clip(ramp(lo, lo + .52 - .16 * t, f) * (.62 + .38 * s) * (1 - .45 * t * (1 - g)), 0, 1) * ramp(1., .88, np.abs(u)) * ramp(1., .88, np.abs(v))))
    return out


if __name__ == '__main__':
    import png2dds
    arg = [x for x in sys.argv[1:] if x != 'png']; out = arg[0] if arg else os.path.join(HERE, '..', '..', 'FX'); os.makedirs(out, exist_ok=True)
    for name, one in (('puffs', puff), ('streaks', wisp)):
        a = np.vstack([np.hstack(one()) for _ in range(ROWS)])                      # the puffs are drawn first only to keep the noise the same
        if name == 'puffs': continue
        a = (a * 255 + .5).astype(np.uint8)
        if 'png' in sys.argv: Image.fromarray(a).save(os.path.join(out, name + '.png'))
        x = np.ones(a.shape + (4,), np.float32); x[..., 3] = a[::-1].astype(np.float32) / 255                                       # DDS rows go bottom-up
        print(name, png2dds.convert(None, os.path.join(out, name + '.dds'), normal=False, force_alpha=True, exact=x))
