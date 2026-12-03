#!/usr/bin/env python3
"""Synthetic unknown-field probe for the v0.53.0 compatibility report.

Adds one top-level field to a copy of the format-76 plate document, asks the
v0.52.0 CLI to save it, and records whether the field survives. This is not a
real format-76 feature; it tests forward preservation of unknown data.
"""
import hashlib
import json
import os
import subprocess
import zipfile

ROOT = os.environ["SC_COMPAT_ROOT"]
EXE52 = os.environ["SC_CLI52"]
EXE53 = os.environ["SC_CLI53"]
SRC = os.path.join(ROOT, "copies", "plate5-v053-format76.sc")
PROBE = os.path.join(ROOT, "copies", "plate5-v053-format76-unknownfield.sc")
SAVED = os.path.join(ROOT, "copies", "plate5-v052-rewritten-unknownfield.sc")
OUT = os.path.join(ROOT, "evidence", "unknown-field-probe.json")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def run(args):
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = p.communicate(timeout=300)
    return {"returncode": p.returncode,
            "stdout": out.decode("utf-8", "replace"),
            "stderr": err.decode("utf-8", "replace")}


def read_doc(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("document.json"))


# Build the probe document.
with zipfile.ZipFile(SRC) as z:
    items = {n: z.read(n) for n in z.namelist()}
doc = json.loads(items["document.json"])
doc["x_future_probe"] = {"kept": True, "n": 7}
items["document.json"] = json.dumps(doc, separators=(",", ":")).encode("utf-8")
with zipfile.ZipFile(PROBE, "w", zipfile.ZIP_DEFLATED) as z:
    for n, b in items.items():
        z.writestr(n, b)

# v0.52.0 saves it to a new path.
save = run([EXE52, "exec", "--in", PROBE, "file.save_as",
            json.dumps({"path": SAVED, "cache": False, "overwrite": True})])
saved_doc = read_doc(SAVED) if os.path.exists(SAVED) else {}

# v0.53.0 reopens the rewritten file.
reopen = run([EXE53, "eval", "--in", SAVED, "--json-out",
              os.path.join(ROOT, "evidence", "unknown-field-reopen.json")])
reopen_data = None
rp = os.path.join(ROOT, "evidence", "unknown-field-reopen.json")
if os.path.exists(rp):
    with open(rp, encoding="utf-8-sig") as f:
        reopen_data = json.load(f)

result = {
    "purpose": "synthetic top-level unknown-field preservation, not a real format-76 feature",
    "source": {"path": SRC, "sha256": sha(SRC), "format": read_doc(SRC).get("format")},
    "probe": {"path": PROBE, "sha256": sha(PROBE), "field": doc["x_future_probe"]},
    "save": save,
    "saved": {"path": SAVED, "sha256": sha(SAVED),
              "format": saved_doc.get("format"),
              "name": saved_doc.get("name"),
              "field_present": "x_future_probe" in saved_doc,
              "field_value": saved_doc.get("x_future_probe")},
    "v053_reopen": {"returncode": reopen["returncode"],
                    "stderr": reopen["stderr"],
                    "body_count": (reopen_data or {}).get("body_count"),
                    "total_volume_mm3": ((reopen_data or {}).get("total") or {}).get("volume_mm3")},
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2)
print(json.dumps(result, indent=2))
