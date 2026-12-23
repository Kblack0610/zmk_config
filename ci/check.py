#!/usr/bin/env python3
"""Offline checks for this ZMK config, run by .githooks/pre-push and by CI (the `check` job).

The firmware build (the reusable zmk workflow in build.yml) needs the Zephyr toolchain and stays CI only.
These checks catch the cheap reds first: a broken YAML manifest, a layer with the wrong key count,
an undefined layer name, a layer key a conditional layer cancels, and a hook or CI job that no longer runs this script. Usage: ci/check.py [root]
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
KEYS = 42  # the Corne: 3 rows of 12 plus 6 thumb keys
errors = []


def err(msg):
    errors.append(msg)


def load_yaml(rel):
    try:
        return yaml.safe_load((ROOT / rel).read_text())
    except (OSError, yaml.YAMLError) as e:
        err(f"{rel}: {e}")
        return None


def check_manifests():
    build = load_yaml("build.yaml")
    # The matrix is `include` rows, or the simple top-level `board` (and `shield`) arrays.
    if build is not None and not (isinstance(build, dict) and (build.get("include") or build.get("board"))):
        err("build.yaml: no `include` rows and no `board` list, so CI would build nothing")
    west = load_yaml("config/west.yml")
    if isinstance(west, dict):
        manifest = west.get("manifest") or {}
        remotes = {r.get("name") for r in manifest.get("remotes") or []}
        default = (manifest.get("defaults") or {}).get("remote")
        for p in manifest.get("projects") or []:
            remote = p.get("remote", default)
            if "url" not in p and remote not in remotes:
                err(f"config/west.yml: project {p.get('name')} names unknown remote {remote}")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def keymap_node(text):
    """The body of the `keymap { ... }` node, so a combo or macro elsewhere is not read as a layer."""
    start = text.find("keymap {")
    if start < 0:
        return ""
    depth = 0
    for i in range(text.index("{", start), len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start:i]
    return text[start:]


def check_keymap():
    path = "config/corne.keymap"
    try:
        text = strip_comments((ROOT / path).read_text())
    except OSError as e:
        err(f"{path}: {e}")
        return
    if text.count("{") != text.count("}"):
        err(f"{path}: {text.count('{')} open braces but {text.count('}')} closing")
    defs = dict(re.findall(r"^#define\s+(L_\w+)\s+(\d+)", text, flags=re.M))
    indexes = sorted(int(v) for v in defs.values())
    if indexes != list(range(len(defs))):
        err(f"{path}: layer indexes {indexes} are not 0..{len(defs) - 1}")
    layers = re.findall(r"\bbindings\s*=\s*<(.*?)>\s*;", keymap_node(text), flags=re.S)
    if len(layers) != len(defs):
        err(f"{path}: {len(defs)} layer defines but {len(layers)} layers in the keymap block")
    for i, body in enumerate(layers):
        if body.count("&") != KEYS:
            err(f"{path}: layer {i} has {body.count('&')} bindings, a Corne needs {KEYS}")
    for name in sorted(set(re.findall(r"\bL_\w+", text)) - set(defs)):
        err(f"{path}: {name} is used but not defined")
    # ZMK turns a then-layer off on every layer change unless all its if-layers are on, so a
    # key bound to that layer turns it on and it drops at once (bf612e7 killed the SYM thumb).
    for then in re.findall(r"then-layer\s*=\s*<\s*(\w+)\s*>", text):
        if re.search(rf"&(?:mo|lt|tog|to|sl)\s+{then}\b", text):
            err(f"{path}: {then} is a conditional then-layer and also bound to a key, so the key cannot hold it on")


def check_pairing():
    hook = ROOT / ".githooks/pre-push"
    code = [l for l in hook.read_text().splitlines() if not l.lstrip().startswith("#")] if hook.is_file() else []
    if not any(re.search(r"python3\s+\S*ci/check\.py", l) for l in code):
        err(".githooks/pre-push: missing, or it does not run ci/check.py")
    wf = ROOT / ".github/workflows/build.yml"
    try:
        jobs = yaml.safe_load(wf.read_text()).get("jobs", {})
    except (OSError, yaml.YAMLError, AttributeError) as e:
        err(f".github/workflows/build.yml: {e}")
        return
    runs = [s.get("run", "") for j in jobs.values() for s in j.get("steps", [])]
    if not any("ci/check.py" in r for r in runs):
        err(".github/workflows/build.yml: no step runs ci/check.py, so CI and the hook have drifted")


for check in (check_manifests, check_keymap, check_pairing):
    check()
for e in errors:
    print(f"check: {e}", file=sys.stderr)
print(f"check: red, {len(errors)} problems" if errors else "check: ok")
sys.exit(1 if errors else 0)
