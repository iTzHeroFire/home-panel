#!/usr/bin/env python3
"""Tidy Home Assistant's configuration.yaml (used by tools/optimize.sh).

1. Merges top-level keys that appear twice (e.g. two `shell_command:` blocks — Home Assistant
   silently ignores one of them). Only plain blocks are merged; anything else is refused.
2. Adds a `recorder:` block (5 days of history, noisy entities left out) if there isn't one.

Usage: python3 ha_config_fix.py /path/to/configuration.yaml [--dry-run]
Exit code 0 = fine (changed or nothing to change), 2 = refused, nothing written.
"""
import re
import sys

KEY = re.compile(r"^([A-Za-z_][\w]*):(.*)$")

RECORDER = """recorder:
  purge_keep_days: 5
  exclude:
    domains:
      - sun
      - update
      - device_tracker
    entity_globs:
      - sensor.*_signal_level
      - number.*_smooth_*
      - select.*_light_preset
      - binary_sensor.*_cloud_connection
      - switch.*_auto_update_enabled
"""


class Refused(Exception):
    pass


def blocks(lines):
    """Split into [(key or None, [lines])]: one entry per top-level key, plus a leading preamble."""
    out = [(None, [])]
    for ln in lines:
        m = KEY.match(ln)
        if m:
            out.append((m.group(1), [ln]))
        else:
            out[-1][1].append(ln)
    return out


def is_plain_block(blk):
    head = KEY.match(blk[0]).group(2).split("#", 1)[0].strip()
    return head == "" and any(l.strip() and not l.lstrip().startswith("#") for l in blk[1:])


def child_entries(blk):
    """{child key: its lines} for the 2-space-indented keys of a block."""
    out, cur = {}, None
    for l in blk[1:]:
        m = re.match(r"^  ([A-Za-z_][\w]*):", l)
        if m:
            cur = m.group(1); out[cur] = [l]
        elif cur and (l.startswith("   ") or not l.strip()):
            out[cur].append(l)
        else:
            cur = None
    return {k: strip_trailing_blank(v) for k, v in out.items()}


def drop_entries(blk, keys):
    """Remove the given child keys (and their nested lines) from a block."""
    out, skip = [blk[0]], False
    for l in blk[1:]:
        m = re.match(r"^  ([A-Za-z_][\w]*):", l)
        if m:
            skip = m.group(1) in keys
        elif l.strip() and not l.startswith("   "):
            skip = False
        if not skip:
            out.append(l)
    return out


def strip_trailing_blank(ls):
    ls = list(ls)
    while ls and not ls[-1].strip():
        ls.pop()
    return ls


def merge_duplicates(text):
    bs = blocks(text.split("\n"))
    seen, merged, result = {}, [], []
    for key, blk in bs:
        if key is None or key not in seen:
            if key is not None:
                seen[key] = len(result)
            result.append((key, blk))
            continue
        first_key, first = result[seen[key]]
        if not (is_plain_block(first) and is_plain_block(blk)):
            raise Refused(f"'{key}' appears twice but isn't a plain block both times; fix it by hand")
        fe, se = child_entries(first), child_entries(blk)
        clash = set(fe) & set(se)
        differ = sorted(k for k in clash if fe[k] != se[k])
        if differ:
            raise Refused(f"'{key}' appears twice and both define {', '.join(differ)} differently; fix it by hand")
        blk = drop_entries(blk, clash)          # exact copies: keep the first one
        body, tail = strip_trailing_blank(first), first[len(strip_trailing_blank(first)):]
        result[seen[key]] = (first_key, body + strip_trailing_blank(blk[1:]) + tail)
        merged.append(key)
    return "\n".join(l for _, blk in result for l in blk), merged


def ensure_recorder(text):
    if any(k == "recorder" for k, _ in blocks(text.split("\n"))):
        return text, False
    return text.rstrip("\n") + "\n\n" + RECORDER, True


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    path, dry = argv[0], "--dry-run" in argv
    original = open(path, encoding="utf-8").read()
    try:
        text, merged = merge_duplicates(original)
    except Refused as e:
        print("REFUSED:", e)
        return 2
    text, added = ensure_recorder(text)
    verb = "would " if dry else ""
    for k in merged:
        print(f"{verb}merge the two '{k}:' blocks into one")
    print(f"{verb}add recorder: keep 5 days, skip noisy entities" if added else "recorder: already set, left alone")
    if text == original:
        print("nothing to change")
        return 0
    if not dry:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
