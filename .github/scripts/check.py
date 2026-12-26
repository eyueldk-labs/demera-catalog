#!/usr/bin/env python3
"""Checks every app's folder: python3 .github/scripts/check.py [base commit]

With a base commit it also looks up, in its registry, each image that base didn't have.
What an app may ask of its server is not checked here: Demera refuses that itself.
Needs PyYAML, Docker Compose and Node 24 or newer.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

FILES = ["template.yaml", "compose.yaml", "deploy.ts"]
KEYS = ["name", "description", "category", "icon", "website"]
# An exact version, like 8.4.13 or v0.66.3.3: never latest, never only a major.
EXACT = re.compile(r"[^@]+:v?\d+\.\d+[\w.-]*(@sha256:[0-9a-f]{64})?")
problems = []
images = set()


def run(*args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)


def check(app: Path):
    def bad(what):
        problems.append(f"{app.name}: {what}")

    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", app.name):
        bad("the folder's name may hold only small letters, digits and single dashes")
    if any(p.is_symlink() for p in [app, *app.rglob("*")]):
        return bad("links are not read")
    missing = [f for f in FILES if not (app / f).is_file()]
    if missing:
        return bad(f"missing {', '.join(missing)}")

    template = yaml.safe_load((app / "template.yaml").read_text())
    if not isinstance(template, dict):
        return bad("template.yaml is not a list of settings")
    for key in KEYS:
        if not template.get(key):
            bad(f"template.yaml has no {key}")
    if template.get("icon") not in [p.name for p in app.iterdir()]:
        bad("the icon that template.yaml names is not in the folder")
    if (app / "schema.json").exists():
        json.loads((app / "schema.json").read_text())

    text = (app / "compose.yaml").read_text()
    # Compose itself says which values a file uses: one without a value is a warning, or an error for ${X:?}.
    used = set(re.findall(r"^(\w+) ", run("docker", "compose", "-f", str(app / "compose.yaml"), "--profile", "*", "config", "--variables").stdout, re.M)) - {"NAME"}
    made = set(re.findall(r"""key: ['"](\w+)['"]""", (app / "deploy.ts").read_text()))
    without = {name for name in used - made if not re.search(r"\$\{" + name + r":?-", text)}
    if without:
        bad(f"deploy.ts doesn't set {', '.join(sorted(without))}")
    env = {**os.environ, **{name: "1" for name in used}}
    out = run("docker", "compose", "-f", str(app / "compose.yaml"), "--profile", "*", "config", "--format", "json", env=env)
    if out.returncode:
        return bad(f"compose.yaml: {out.stderr.strip()}")
    services = json.loads(out.stdout).get("services")
    if not services:
        return bad("compose.yaml has no services")
    for name, service in services.items():
        image = service.get("image", "")
        images.add(image)
        if not EXACT.fullmatch(image):
            bad(f"{name}: the image needs an exact version, not {image or 'a build'}")

    script = (app / "deploy.ts").resolve().as_uri()
    out = run("node", "--input-type=module", "-e", f"if (typeof (await import({script!r})).default !== 'function') throw new Error('no default function')")
    if out.returncode:
        bad(f"deploy.ts doesn't load: {out.stderr.strip()}")


def look_up(image):
    for wait in (5, 20, 0):
        out = run("docker", "manifest", "inspect", image)
        if out.returncode == 0:
            return
        time.sleep(wait)
    problems.append(f"{image}: {out.stderr.strip()}")


apps = sorted(p for p in Path(".").iterdir() if p.is_dir() and not p.name.startswith(".") and p.name != "LICENSES")
for app in apps:
    try:
        check(app)
    except (yaml.YAMLError, ValueError) as error:
        problems.append(f"{app.name}: {error}")

if len(sys.argv) > 1:
    before = run("git", "grep", "-h", "image:", sys.argv[1], "--", "*/compose.yaml", check=True).stdout
    for image in sorted(i for i in images if i and i not in re.split(r"[\s'\"]+", before)):
        look_up(image)

print("\n".join(problems) or f"{len(apps)} apps are fine")
sys.exit(bool(problems))
