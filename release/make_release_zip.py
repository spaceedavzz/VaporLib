"""Makes release/VaporLib-<version>.zip from GameData/VaporLib. The version comes from VaporLib.version. Never overwrites a zip.
    python release/make_release_zip.py"""
import json, os, sys, zipfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); M = os.path.join(R, "GameData", "VaporLib")
v = json.load(open(os.path.join(M, "VaporLib.version"), encoding="utf-8"))["VERSION"]
out = os.path.join(R, "release", "VaporLib-%d.%d.%d.zip" % (v["MAJOR"], v["MINOR"], v["PATCH"]))
if os.path.exists(out): sys.exit("already there: " + out)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for d, ds, fs in os.walk(M):
        ds[:] = sorted(x for x in ds if x != "__pycache__")
        for f in sorted(fs): p = os.path.join(d, f); z.write(p, os.path.relpath(p, R).replace("\\", "/"))
print("made", out)
