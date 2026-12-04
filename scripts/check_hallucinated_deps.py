#!/usr/bin/env python3
"""Catch AI-hallucinated / slopsquatted dependencies before they reach the build.

For every package in the given requirements files:
  FAIL  if it does not exist on PyPI (hallucinated name -> attacker can register it)
  FAIL  if its first release is newer than MIN_AGE_DAYS (fresh squat)
  WARN  if it has very few releases (low-reputation package)
Usage: check_hallucinated_deps.py services/*/requirements.txt
"""
import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.request

MIN_AGE_DAYS = 90
MIN_RELEASES = 3
ALLOWLIST = set()  # internal packages published to a private index


def names(path):
    for line in open(path):
        line = line.split("#")[0].strip()
        if not line or line.startswith("-"):
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)", line)
        if m:
            yield m.group(1).lower()


def check(pkg):
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/json", timeout=15) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        return "FAIL", "not on PyPI (possible hallucination)" if e.code == 404 else f"HTTP {e.code}"
    except (urllib.error.URLError, OSError, ValueError):
        # Timeouts, DNS failures, refused connections and bad JSON: fail closed, never skip the check.
        return "FAIL", "could not verify (network error)"
    uploads = [f["upload_time_iso_8601"] for files in data["releases"].values() for f in files]
    if not uploads:
        return "FAIL", "no released files"
    first = dt.datetime.fromisoformat(min(uploads).replace("Z", "+00:00"))
    age = (dt.datetime.now(dt.timezone.utc) - first).days
    if age < MIN_AGE_DAYS:
        return "FAIL", f"first published {age} days ago"
    if len(data["releases"]) < MIN_RELEASES:
        return "WARN", f"only {len(data['releases'])} releases"
    return "OK", f"{age} days old, {len(data['releases'])} releases"


def main(files):
    failed = False
    for f in files:
        for pkg in names(f):
            if pkg in ALLOWLIST:
                continue
            status, why = check(pkg)
            print(f"[{status}] {f}: {pkg} - {why}")
            failed |= status == "FAIL"
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
