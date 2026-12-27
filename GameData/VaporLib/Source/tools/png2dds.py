"""PNG -> DDS for KSP (BC1 / BC3 with a full mip chain), in numpy, run inside Blender (it reads the PNG).
- rows are written bottom-up (Blender's pixel order), which is how KSP wants DDS (a PNG converted without the flip
  shows upside down in game);
- *_NRM files become DXT5nm (R=1, G=y, A=x), the layout KSP's bumped shaders unpack; KSP converts PNG normal maps to
  this itself but takes DDS as-is;
- BC3 when the image has any alpha below 255 (spec / smoothness masks in alpha), else BC1.
Masters: with --move-masters each PNG goes to <its folder>/PluginData/png/ (the GameDatabase skips PluginData), so the
game loads only the DDS and the generators can rebuild from the master.
    blender -b --factory-startup -P png2dds.py -- [--move-masters] [--check] <png> [<png> ...]
or from another Blender script:  import png2dds; png2dds.convert(png_path, dds_path)"""
import os, sys, struct, shutil
import numpy as np


def load_rgba(path):
    import bpy
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return (np.clip(a.reshape(h, w, 4), 0, 1) * 255 + 0.5).astype(np.uint8)        # row 0 = bottom


def _blocks(img):
    h, w, c = img.shape
    ph, pw = (h + 3) // 4 * 4, (w + 3) // 4 * 4
    if (ph, pw) != (h, w):
        img = np.pad(img, ((0, ph - h), (0, pw - w), (0, 0)), mode='edge')
    return img.reshape(ph // 4, 4, pw // 4, 4, c).transpose(0, 2, 1, 3, 4).reshape(-1, 16, c), ph // 4, pw // 4


def _bc1_color(rgb):
    """rgb (N,16,3) uint8 -> (N,8) uint8 colour blocks, always 4-colour mode (c0 > c1)."""
    x = rgb.astype(np.float32)
    mean = x.mean(1, keepdims=True); d = x - mean
    cov = np.einsum('nki,nkj->nij', d, d)
    axis = np.ones((len(x), 3), np.float32)
    for _ in range(8):                                                 # power iteration: principal axis per block
        axis = np.einsum('nij,nj->ni', cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1e-6)
    t = np.einsum('nki,ni->nk', d, axis)
    tmin, tmax = t.min(1), t.max(1); inset = (tmax - tmin) / 16
    e0 = mean[:, 0] + axis * (tmax - inset)[:, None]; e1 = mean[:, 0] + axis * (tmin + inset)[:, None]
    def q565(e):
        e = np.clip(e, 0, 255)
        r = np.round(e[:, 0] * 31 / 255).astype(np.uint16); g = np.round(e[:, 1] * 63 / 255).astype(np.uint16)
        b = np.round(e[:, 2] * 31 / 255).astype(np.uint16)
        return (r << 11) | (g << 5) | b
    def ex565(c):
        r = (c >> 11) & 31; g = (c >> 5) & 63; b = c & 31
        return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], 1).astype(np.float32)
    c0, c1 = q565(e0), q565(e1)
    sw = c0 < c1; c0[sw], c1[sw] = c1[sw], c0[sw].copy()
    eq = c0 == c1
    c1[eq & (c0 > 0)] -= 1; c0[eq & (c0 == 0)] += 1                   # keep c0 > c1 so the block stays 4-colour
    p0, p1 = ex565(c0), ex565(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)  # (N,4,3)
    dist = ((x[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)      # (N,16,4)
    idx = dist.argmin(-1).astype(np.uint32)
    bits = np.zeros(len(x), np.uint32)
    for i in range(16): bits |= idx[:, i] << (2 * i)
    out = np.empty((len(x), 8), np.uint8)
    out[:, 0] = c0 & 255; out[:, 1] = c0 >> 8; out[:, 2] = c1 & 255; out[:, 3] = c1 >> 8
    for k in range(4): out[:, 4 + k] = (bits >> (8 * k)) & 255
    return out


def _bc1_green(y):
    """y (N,16) float 0..255 -> (N,8) uint8 colour blocks of a relief map: red full, the value in green (coarsely in blue).
    Green has only 6 bits, but two ends one step apart leave thirds between them, so a nearly flat block keeps its small
    tilts. (2026-12-25; before, such a block was rounded to one step of 1.8 deg: little squares where a hull mirrors the horizon)"""
    out = np.empty((len(y), 8), np.uint8); g8 = lambda g: (g << 2) | (g >> 4)
    for s0 in range(0, len(y), 65536):
        v = y[s0:s0 + 65536].astype(np.float32); n = len(v); lo = np.floor(v.min(1) * 63 / 255).astype(np.int32); hi = np.ceil(v.max(1) * 63 / 255).astype(np.int32)
        be = np.full(n, np.inf, np.float32); b0 = np.zeros(n, np.int32); b1 = np.zeros(n, np.int32); bi = np.zeros((n, 16), np.uint8)
        for d1 in (0, 1, -1):
            for d0 in (0, -1, 1):
                g1 = np.clip(lo + d1, 0, 62); g0 = np.maximum(np.clip(hi + d0, 1, 63), g1 + 1); p0, p1 = g8(g0).astype(np.float32), g8(g1).astype(np.float32)
                d = v[:, :, None] - np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)[:, None, :]; i = np.abs(d).argmin(-1); r = np.take_along_axis(d, i[..., None], -1)[..., 0]
                e = (r * r).sum(1) + .5 * r.sum(1) ** 2 / 4; m = e < be                       # the block's mean counts too
                be[m] = e[m]; b0[m] = g0[m]; b1[m] = g1[m]; bi[m] = i[m]
        c0 = (31 << 11) | (b0 << 5) | (b0 >> 1); c1 = (31 << 11) | (b1 << 5) | (b1 >> 1); bits = np.zeros(n, np.uint32)
        for k in range(16): bits |= bi[:, k].astype(np.uint32) << np.uint32(2 * k)
        o = out[s0:s0 + 65536]; o[:, 0] = c0 & 255; o[:, 1] = c0 >> 8; o[:, 2] = c1 & 255; o[:, 3] = c1 >> 8
        for k in range(4): o[:, 4 + k] = (bits >> np.uint32(8 * k)) & 255
    return out


def _bc3_alpha(a):
    """a (N,16) uint8 (or float 0..255) -> (N,8) uint8 alpha blocks (8-value mode)."""
    a0 = np.ceil(a.max(1)).astype(np.int32); a1 = np.floor(a.min(1)).astype(np.int32)
    eq = a0 == a1; a0[eq & (a0 < 255)] += 1; a1[eq & (a1 == 255)] -= 1
    pal = np.stack([a0, a1] + [((7 - i) * a0 + i * a1) / 7.0 for i in range(1, 7)], 1).astype(np.float32)
    idx = np.abs(a[:, :, None].astype(np.float32) - pal[:, None, :]).argmin(-1).astype(np.uint64)
    bits = np.zeros(len(a), np.uint64)
    for i in range(16): bits |= idx[:, i] << np.uint64(3 * i)
    out = np.empty((len(a), 8), np.uint8)
    out[:, 0] = a0; out[:, 1] = a1
    for k in range(6): out[:, 2 + k] = ((bits >> np.uint64(8 * k)) & np.uint64(255)).astype(np.uint8)
    return out


def _mips(img):
    lv = [img]; fl = img.dtype.kind == 'f'
    while lv[-1].shape[0] > 1 or lv[-1].shape[1] > 1:
        m = lv[-1].astype(np.float32); h, w = m.shape[:2]
        if h > 1: m = (m[0::2] + m[1::2]) / 2
        if w > 1: m = (m[:, 0::2] + m[:, 1::2]) / 2
        lv.append(m if fl else (m + 0.5).astype(np.uint8))
    return lv


def convert(png, dds, normal=None, force_alpha=None, exact=None):
    """Write `dds` from `png`. normal: None = by name (*_NRM). exact: a relief map as floats 0..1 (h, w, 3), finer than the
    png's 8 bits. Returns (format, levels, bytes)."""
    img = load_rgba(png) if exact is None else np.clip(exact, 0, 1).astype(np.float32) * 255
    if normal is None: normal = os.path.splitext(os.path.basename(png))[0].upper().endswith('_NRM')
    if normal:
        n = np.empty(img.shape[:2] + (4,), np.float32); n[..., 3] = img[..., 0]; n[..., 0] = 255; n[..., 1] = n[..., 2] = img[..., 1]; img = n
        bc3 = True
    else:
        bc3 = force_alpha if force_alpha is not None else bool((img[..., 3] < 255).any())
    data = bytearray()
    levels = _mips(img)
    for lv in levels:
        blk, by, bx = _blocks(lv)
        col = _bc1_green(blk[:, :, 1]) if normal else _bc1_color(blk[:, :, :3])
        data += (np.concatenate([_bc3_alpha(blk[:, :, 3]), col], 1) if bc3 else col).tobytes()
    h, w = img.shape[:2]
    top = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * (16 if bc3 else 8)
    hdr = struct.pack('<4s7I44x2I4s5I5I', b'DDS ', 124, 0xA1007, h, w, top, 0, len(levels),
                      32, 0x4, b'DXT5' if bc3 else b'DXT1', 0, 0, 0, 0, 0,
                      0x401008, 0, 0, 0, 0)
    with open(dds, 'wb') as f:
        f.write(hdr); f.write(data)
    return ('DXT5nm' if normal else 'DXT5' if bc3 else 'DXT1'), len(levels), len(hdr) + len(data)


def master(part_dir, name):
    """Where a generator keeps the PNG master of texture `name` of the part in `part_dir`."""
    return os.path.join(part_dir, 'PluginData', 'png', name + '.png')


def save_texture(img, part_dir, name=None, exact=None):
    """Generators: save a baked bpy image as its PNG master and write the game copy <part_dir>/<name>.dds (exact: see convert)."""
    name = name or img.name
    src = master(part_dir, name); os.makedirs(os.path.dirname(src), exist_ok=True)
    img.filepath_raw = src; img.file_format = 'PNG'; img.save()
    fmt, nl, size = convert(src, os.path.join(part_dir, name + '.dds'), exact=exact)
    print(f'[png2dds] {name}.dds {fmt}, {size / 1024:,.0f} KB', flush=True)


def render_dir(src_dir):
    """Renders go to <Source>/PluginData/renders so KSP does not load them as textures."""
    d = os.path.join(src_dir, 'PluginData', 'renders'); os.makedirs(d, exist_ok=True)
    return d


def decode_top(dds):
    """Top level back to RGBA (rows bottom-up, as written) - for checking."""
    raw = open(dds, 'rb').read()
    h, w = struct.unpack('<II', raw[12:20]); fourcc = raw[84:88]
    bc3 = fourcc == b'DXT5'; bs = 16 if bc3 else 8
    nb = ((w + 3) // 4) * ((h + 3) // 4)
    b = np.frombuffer(raw, np.uint8, nb * bs, 128).reshape(nb, bs)
    cb = b[:, 8:] if bc3 else b
    c0 = cb[:, 0].astype(np.uint16) | (cb[:, 1].astype(np.uint16) << 8); c1 = cb[:, 2].astype(np.uint16) | (cb[:, 3].astype(np.uint16) << 8)
    def ex(c):
        r = (c >> 11) & 31; g = (c >> 5) & 63; bl = c & 31
        return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (bl << 3) | (bl >> 2)], 1).astype(np.float32)
    p0, p1 = ex(c0), ex(c1); pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)
    bits = cb[:, 4].astype(np.uint32) | (cb[:, 5].astype(np.uint32) << 8) | (cb[:, 6].astype(np.uint32) << 16) | (cb[:, 7].astype(np.uint32) << 24)
    idx = np.stack([(bits >> (2 * i)) & 3 for i in range(16)], 1)
    rgb = np.take_along_axis(pal, idx[:, :, None].astype(np.int64).repeat(3, 2), 1)
    a = np.full((nb, 16), 255, np.float32)
    if bc3:
        a0 = b[:, 0].astype(np.float32); a1 = b[:, 1].astype(np.float32)
        apal = np.stack([a0, a1] + [((7 - i) * a0 + i * a1) / 7 for i in range(1, 7)], 1)
        ab = np.zeros(nb, np.uint64)
        for k in range(6): ab |= b[:, 2 + k].astype(np.uint64) << np.uint64(8 * k)
        ai = np.stack([((ab >> np.uint64(3 * i)) & np.uint64(7)).astype(np.int64) for i in range(16)], 1)
        a = np.take_along_axis(apal, ai, 1)
    px = np.concatenate([rgb, a[:, :, None]], 2)
    by, bx = (h + 3) // 4, (w + 3) // 4
    return px.reshape(by, bx, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(by * 4, bx * 4, 4)[:h, :w]


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    move = '--move-masters' in argv; check = '--check' in argv
    for png in [a for a in argv if not a.startswith('--')]:
        dds = os.path.splitext(png)[0] + '.dds'
        fmt, nl, size = convert(png, dds)
        msg = f'[png2dds] {png} -> {fmt}, {nl} mips, {size / 1024:,.0f} KB'
        if check:
            ref = load_rgba(png).astype(np.float32)
            if fmt == 'DXT5nm':
                r2 = ref.copy(); r2[..., 3] = ref[..., 0]; r2[..., 0] = 255; r2[..., 2] = ref[..., 1]; ref = r2
            dec = decode_top(dds)
            mse = ((dec - ref) ** 2).mean(axis=(0, 1))
            psnr = [10 * np.log10(255 ** 2 / m) if m > 0 else 99 for m in mse]
            msg += '  PSNR R/G/B/A ' + '/'.join(f'{v:.1f}' for v in psnr) + ' dB'
        if move:
            md = os.path.join(os.path.dirname(png), 'PluginData', 'png'); os.makedirs(md, exist_ok=True)
            shutil.move(png, os.path.join(md, os.path.basename(png))); msg += '  (master -> PluginData/png)'
        print(msg, flush=True)
