#!/usr/bin/env python3
"""Checks submitted maps. Needs only Python and git.

A submission is read purely as data, straight out of git's storage: nothing from it is
checked out, imported or run, so odd file names and links in it can do no harm.

  check_maps.py pr  --repo DIR --base REF --head REF [--summary FILE] [--picture URL]
  check_maps.py all --repo DIR --ref REF
"""
import argparse, array, hashlib, json, math, re, struct, subprocess, sys, unicodedata
from pathlib import Path

MB = 1 << 20
LIMITS = {"Map.bin": 50 * MB, "room.jpg": 5 * MB, "room.json": MB, "grid.json": MB, "features.json": MB, "places.json": MB, "map.json": MB}
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*-[0-9a-f]{6}")
SCHEMAS = Path(__file__).resolve().parent.parent / "schema"


class Bad(Exception):
    """A reason to refuse a map, in words its maker can act on."""


def need(ok, why):
    if not ok:
        raise Bad(why)


# ---- git ----
def git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if p.returncode:
        raise SystemExit("git " + args[0] + " failed: " + p.stderr.decode("utf-8", "replace")[:400])
    return p.stdout


def tree(repo, ref, path):
    """Every file below path: name -> (mode, object id)."""
    out = {}
    for line in git(repo, "ls-tree", "-r", "-z", "--full-tree", ref, "--", path).split(b"\0"):
        if line:
            meta, name = line.split(b"\t", 1)
            mode, _, oid = meta.decode().split()
            out[name.decode("utf-8", "replace")] = (mode, oid)
    return out


# ---- JSON ----
def read_json(name, data):
    def pairs(p):
        need(len({k for k, _ in p}) == len(p), f"{name}: the same key appears twice.")
        return dict(p)

    def number(_):
        raise Bad(f"{name}: a number is not a real number.")

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=number)
    except (ValueError, RecursionError):
        raise Bad(f"{name} is not valid JSON.") from None


def fits(v, s, root, at):
    """The part of JSON Schema that the files in schema/ use."""
    if "$ref" in s:
        s = root["definitions"][s["$ref"].rsplit("/", 1)[1]]
    if "oneOf" in s:
        kind = next((o for o in s["oneOf"] if isinstance(v, dict) and o["properties"]["type"]["const"] == v.get("type")), None)
        need(kind, f"{at}: unknown type.")
        return fits(v, kind, root, at)
    if "const" in s:
        need(type(v) is type(s["const"]) and v == s["const"], f"{at} must be {s['const']!r}.")
    if "enum" in s:
        need(v in s["enum"], f"{at} is not one of the known values.")
    t = s.get("type")
    is_number = isinstance(v, (int, float)) and not isinstance(v, bool)
    right = {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str), "boolean": isinstance(v, bool), "number": is_number, "integer": is_number and isinstance(v, int)}
    need(t is None or right[t], f"{at} must be of type {t}.")
    if is_number:
        need(abs(v) < 1e15 and math.isfinite(v) and s.get("minimum", v) <= v <= s.get("maximum", v), f"{at} is out of range.")
    if isinstance(v, str):
        need(s.get("minLength", 0) <= len(v) <= s.get("maxLength", 200), f"{at} is too short or too long.")
        need("pattern" not in s or re.fullmatch(s["pattern"], v), f"{at} is not written the right way.")
    if isinstance(v, list):
        need(s.get("minItems", 0) <= len(v) <= s.get("maxItems", 2000), f"{at} has too few or too many entries.")
        for i, x in enumerate(v):
            fits(x, s["items"], root, f"{at}[{i}]")
    if isinstance(v, dict):
        known = s.get("properties", {})
        for k in s.get("required", []):
            need(k in v, f"{at}: {k} is missing.")
        for k, x in v.items():
            need(k in known, f"{at}: unexpected entry {show(k)}.")
            fits(x, known[k], root, f"{at}.{k}")


def load(name, data):
    v = read_json(name, data)
    s = json.loads((SCHEMAS / name.replace(".json", ".schema.json")).read_text("utf-8"))
    fits(v, s, s, name)
    return v


# ---- The parts of a map ----
def plain(text, at):
    """Names are read aloud and shown to others: no invisible, control or direction-changing characters."""
    need(text == text.strip() and text, f"{at} is empty or starts or ends with a space.")
    for c in text:
        need(c in "\u200c\u200d" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cs", "Zl", "Zp"), f"{at} contains a hidden character.")


def check_bin(b):
    need(b[:8] == b"KANNU002", "Map.bin is not a Kannu map (it must start with KANNU002).")
    need(len(b) >= 28, "Map.bin is cut off.")
    n, *box = struct.unpack("<i4f", b[8:28])
    need(all(map(math.isfinite, box)) and 0 < box[2] - box[0] < 500 and 0 < box[3] - box[1] < 500, "Map.bin has impossible bounds.")
    need(0 < n <= 20000, "Map.bin has an impossible number of pictures.")
    at = 28
    for _ in range(n):
        need(at + 20 <= len(b), "Map.bin is cut off.")
        *where, points = struct.unpack("<4fi", b[at:at + 20])
        need(all(map(math.isfinite, where)) and 0 < points <= 768 and at + 20 + points * 76 <= len(b), "Map.bin is damaged.")
        xyz = array.array("f", b[at + 20:at + 20 + points * 12])
        if sys.byteorder == "big":
            xyz.byteswap()
        need(all(map(math.isfinite, xyz)), "Map.bin has a point without a real position.")
        at += 20 + points * 76
    need(at == len(b), "Map.bin has extra data at its end.")
    return box


def check_jpg(b):
    """Returns width and height. Only the picture itself is allowed: no camera, place or comment data."""
    need(b[:2] == b"\xff\xd8", "room.jpg is not a JPEG picture.")
    at, size = 2, None
    while True:
        need(at + 4 <= len(b) and b[at] == 0xFF, "room.jpg is damaged.")
        kind, length = b[at + 1], int.from_bytes(b[at + 2:at + 4], "big")
        need(kind in (0xE0, 0xDB, 0xC4, 0xC0, 0xC2, 0xDD, 0xDA), "room.jpg carries extra information, such as camera details. Share it from Kannu Map Maker, which removes it.")
        need(length >= 2 and at + 2 + length <= len(b), "room.jpg is damaged.")
        if kind == 0xE0:
            need(b[at + 4:at + 9] == b"JFIF\0" and length == 16, "room.jpg carries extra information.")
        if kind in (0xC0, 0xC2):
            need(size is None and length >= 8, "room.jpg is damaged.")
            size = int.from_bytes(b[at + 7:at + 9], "big"), int.from_bytes(b[at + 5:at + 7], "big")
        at += 2 + length
        if kind == 0xDA:
            while True:
                at = b.find(b"\xff", at)
                need(0 <= at < len(b) - 1, "room.jpg is cut off.")
                if b[at + 1] == 0 or 0xD0 <= b[at + 1] <= 0xD7:
                    at += 2
                else:
                    break
            if b[at + 1] == 0xD9:
                need(at + 2 == len(b), "room.jpg has extra data at its end.")
                need(size and 0 < size[0] <= 4000 and 0 < size[1] <= 4000, "room.jpg has an impossible size.")
                return size


def check(files, map_id):
    """Checks one whole map, given as name -> bytes. Returns what is worth showing to a reviewer."""
    need(ID.fullmatch(map_id) and len(map_id) <= 60, "The folder name must be small letters, digits and dashes, ending in six characters from 0-9 and a-f.")
    for n in LIMITS:
        need(n in files, f"{n} is missing.")
        need(len(files[n]) <= LIMITS[n], f"{n} is larger than {LIMITS[n] // MB} MB.")
    need(set(files) == set(LIMITS), "There are files that don't belong in a map.")
    info = load("map.json", files["map.json"])
    need(info["id"] == map_id, "map.json has another id than its folder.")
    plain(info["name"], "The map's name")
    plain(info["credit"], "The name to credit")
    need(set(info["files"]) == set(LIMITS) - {"map.json"}, "map.json must list the six other files.")
    for n, f in info["files"].items():
        need(f["bytes"] == len(files[n]) and f["sha256"] == hashlib.sha256(files[n]).hexdigest(), f"{n} doesn't match its size and checksum in map.json.")
    box = check_bin(files["Map.bin"])
    room, grid, features, places = (load(n, files[n]) for n in ("room.json", "grid.json", "features.json", "places.json"))
    need(check_jpg(files["room.jpg"]) == (room["width"], room["height"]), "room.jpg and room.json have different sizes.")
    rows, cell, w, h = grid["rows"], grid["cellSize"], grid["width"], grid["height"]
    need(len(rows) == h and all(len(r) == w for r in rows), "grid.json has rows of the wrong length.")
    need(any("." in r for r in rows), "The floor plan has no clear floor.")
    x0, y0 = grid["originX"], grid["originY"]
    need(abs(x0 - box[0]) < .01 and abs(y0 - box[1]) < .01 and abs(room["originX"] - x0) < .01 and abs(room["originY"] - y0) < .01, "The files are not from the same map.")

    def inside(p, what):
        need(x0 - .01 <= p[0] <= x0 + w * cell + .01 and y0 - .01 <= p[1] <= y0 + h * cell + .01, f"{what} is outside the floor plan.")

    items = features["objects"] + features["doors"] + features["accessPoints"]
    need(len({i["id"] for i in items}) == len(items), "Two things in features.json have the same id.")
    names = [i["name"] for i in items if "name" in i]
    need(len({n.casefold() for n in names}) == len(names), "Two things in features.json have the same name.")
    for n in names:
        plain(n, "A name in features.json")
    for o in features["objects"]:
        s = o["shape"]
        for p in s["corners"] if s["type"] == "polygon" else [s["centre"]] if s["type"] == "circle" else [s["at"]]:
            inside(p, o["name"])
        for a in o["access"]:
            inside(a["at"], o["name"])
        need(sum(a["main"] for a in o["access"]) == 1, f"{show(o['name'])} needs one main access point.")
    for d in features["doors"]:
        inside(d["a"], "A door"), inside(d["b"], "A door")
    for a in features["accessPoints"]:
        inside(a["at"], a["name"])
    known = set(names)
    for p in places:
        need(p["name"] in known, f"places.json names {show(p['name'])}, which features.json doesn't have.")
        inside((p["x"], p["y"]), p["name"]), inside((p["markX"], p["markY"]), p["name"])
        c, r = int((p["x"] - x0) / cell), int((p["y"] - y0) / cell)
        need(0 <= c < w and 0 <= r < h and rows[r][c] == ".", f"The spot to guide people to for {show(p['name'])} is not on clear floor.")
    need(features.get("location") == info.get("location"), "The location in features.json and map.json differ.")
    return info, grid, features, places


# ---- What a reviewer sees ----
def show(text):
    """Text from a submission, made harmless for Markdown and HTML: no links, pictures, mentions or tags."""
    text = "".join(c if unicodedata.category(c)[0] != "C" else "?" for c in str(text))[:200]
    return "".join(f"&#{ord(c)};" if c in "\\`*_{}[]()<>#+-.!|~@&:/\"'" else c for c in text)


def plan(grid, marks):
    rows = [["█" if c == "#" else "·" if c == "." else " " for c in r] for r in grid["rows"]]
    for letter, (x, y) in marks:
        c, r = int((x - grid["originX"]) / grid["cellSize"]), int((y - grid["originY"]) / grid["cellSize"])
        rows[min(max(r, 0), len(rows) - 1)][min(max(c, 0), len(rows[0]) - 1)] = letter
    return "\n".join("".join(r).rstrip() for r in reversed(rows)).strip("\n")


def middle(o):
    s = o["shape"]
    p = s["corners"] if s["type"] == "polygon" else [s["centre"] if s["type"] == "circle" else s["at"]]
    return sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)


def report(found, files, old, picture):
    info, grid, features, _ = found
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    things = [(o["name"], o.get("kind", "object"), middle(o)) for o in features["objects"]]
    things += [(d.get("name", "(no name)"), {"inside": "door", "both": "entrance and exit"}.get(d["use"], d["use"]), ((d["a"][0] + d["b"][0]) / 2, (d["a"][1] + d["b"][1]) / 2)) for d in features["doors"]]
    things += [(a["name"], a["kind"], a["at"]) for a in features["accessPoints"]]
    clear = sum(r.count(".") for r in grid["rows"]) * grid["cellSize"] ** 2
    out = ["## ✅ The files are in order. A person still has to look.", "", f"**{show(info['name'])}**, version {info['revision']}, {info['date']}, {sum(map(len, files.values())) / MB:.1f} MB, about {clear:.0f} square metres of clear floor. Shared by {show(info['credit'])} under ODbL 1.0, contents under DbCL 1.0.", ""]
    if old:
        out += [f"⚠️ **This changes a map that is already public** ({show(old['name'])}, version {old['revision']}). Check that it comes from the person who shared it first.", ""]
    at = info.get("location")
    out += [f"📍 **It includes a location:** {at['latitude']}, {at['longitude']}. Check that this place may be shown to everyone." if at else "It includes no location.", "", "### Names in this map", "", "| On the plan | Name | What it is |", "|---|---|---|"]
    out += [f"| {letters[i] if i < len(letters) else '–'} | {show(n)} | {show(k)} |" for i, (n, k, _) in enumerate(things)] or ["| – | Nothing is named | – |"]
    out += ["", "### Floor plan", "", "█ blocked, · clear floor, letters are the things above.", "", "```text", plan(grid, list(zip(letters, (p for _, _, p in things)))), "```", ""]
    if picture:
        out += ["### Picture", "", f"![The room from above]({picture})", ""]
    return "\n".join(out)


# ---- The two ways to run it ----
def read(repo, entries, map_id):
    files = {}
    for path, (mode, oid) in entries.items():
        name = path[len(f"maps/{map_id}/"):]
        need(name in LIMITS, f"{show(path)} doesn't belong in a map.")
        need(mode == "100644", f"{name} must be an ordinary file.")
        need(int(git(repo, "cat-file", "-s", oid)) <= LIMITS[name], f"{name} is larger than {LIMITS[name] // MB} MB.")
        files[name] = git(repo, "cat-file", "blob", oid)
    return files


def check_pr(a):
    base = git(a.repo, "merge-base", a.base, a.head).decode().strip()
    raw = [x.decode("utf-8", "replace") for x in git(a.repo, "diff-tree", "-r", "-z", "--no-renames", "--name-only", base, a.head).split(b"\0") if x]
    need(raw, "Nothing was changed.")
    mine = [p for p in raw if p.startswith("maps/")]
    if not mine:
        return "## ⚠️ This changes the repository itself, not a map\n\nOnly merge it if you know why every line is there."
    for p in raw:
        need(p in mine, f"A map may only add files in its own folder below maps/, but this also changes {show(p)}.")
    ids = {p.split("/")[1] for p in mine}
    need(len(ids) == 1, "Share one map at a time.")
    map_id = ids.pop()
    entries = tree(a.repo, a.head, f"maps/{map_id}")
    if not entries:
        return f"## ⚠️ This removes the map {show(map_id)}\n\nCheck that it is asked for by the person who shared it, or that there is a good reason."
    files = read(a.repo, entries, map_id)
    found = check(files, map_id)
    now = tree(a.repo, a.base, f"maps/{map_id}/map.json")
    old = json.loads(git(a.repo, "cat-file", "blob", next(iter(now.values()))[1])) if now else None
    need(old is None or found[0]["revision"] > old["revision"], "There is already a map with this id. A newer version needs a higher revision number.")
    need(old is not None or found[0]["revision"] == 1, "A new map starts at revision 1.")
    return report(found, files, old, a.picture and f"{a.picture}/maps/{map_id}/room.jpg")


def check_all(a):
    folders = {}
    for path, e in tree(a.repo, a.ref, "maps").items():
        if path != "maps/README.md":
            folders.setdefault(path.split("/")[1], {})[path] = e
    for map_id, entries in sorted(folders.items()):
        try:
            check(read(a.repo, entries, map_id), map_id)
        except Bad as e:
            raise Bad(f"{show(map_id)}: {e}") from None
    return f"{len(folders)} maps are in order."


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["pr", "all"])
    p.add_argument("--repo", default=".")
    p.add_argument("--base")
    p.add_argument("--head")
    p.add_argument("--ref", default="HEAD")
    p.add_argument("--summary")
    p.add_argument("--picture")
    a = p.parse_args()
    try:
        text, code = (check_pr if a.what == "pr" else check_all)(a), 0
    except Bad as e:
        text, code = f"## ❌ This map can't be accepted yet\n\n{e}", 1
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
