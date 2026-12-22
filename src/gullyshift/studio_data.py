"""Validated, portable Track Studio documents. Imported files are always data."""

import base64
import binascii
import json
import re
import struct
import uuid
import zlib

from pygame import Vector2

from gullyshift.track import Track

GRID = 80
BOUNDS = (1760, 1520)
KINDS = ("road", "curve", "junction")
SCENERY = ("barrier", "market", "wall", "lamp", "image")
THEMES = ("canal_ring", "karachi_seafront", "islamabad_margalla", "murree_hill")
MAX_FILE = 3 * 1024 * 1024
MAX_IMAGE = 256 * 1024
ID_PATTERN = re.compile(r"custom_[0-9a-f]{32}\Z")


def new_document():
    return {
        "version": 1,
        "id": "custom_" + uuid.uuid4().hex,
        "name": "Untitled Track",
        "width": 130,
        "nodes": [],
        "scenery": [],
    }


def valid_id(value):
    return isinstance(value, str) and bool(ID_PATTERN.fullmatch(value))


def png_bytes(encoded):
    if not isinstance(encoded, str) or len(encoded) > (MAX_IMAGE * 4 // 3 + 8):
        raise ValueError("Image is too large")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Invalid image encoding") from exc
    validate_png(raw)
    return raw


def validate_png(raw):
    if len(raw) > MAX_IMAGE or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Use a PNG smaller than 256 KB")
    offset, chunks, compressed = 8, [], bytearray()
    width = height = channels = 0
    while offset < len(raw) and len(chunks) < 1024:
        if offset + 12 > len(raw):
            raise ValueError("Invalid PNG")
        size = int.from_bytes(raw[offset : offset + 4], "big")
        kind = raw[offset + 4 : offset + 8]
        end = offset + 12 + size
        if end > len(raw):
            raise ValueError("Invalid PNG chunk")
        data = raw[offset + 8 : end - 4]
        if zlib.crc32(kind + data) & 0xFFFFFFFF != int.from_bytes(raw[end - 4 : end], "big"):
            raise ValueError("Invalid PNG checksum")
        if not chunks and kind != b"IHDR":
            raise ValueError("Invalid PNG header")
        if kind == b"IHDR":
            if chunks or size != 13:
                raise ValueError("Invalid PNG header")
            width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", data)
            if not (
                1 <= width <= 256
                and 1 <= height <= 256
                and depth == 8
                and color in (0, 2, 4, 6)
                and comp == filt == interlace == 0
            ):
                raise ValueError("Use an 8-bit, non-interlaced PNG up to 256 x 256")
            channels = {0: 1, 2: 3, 4: 2, 6: 4}[color]
        elif kind == b"IDAT":
            compressed.extend(data)
        elif kind == b"IEND":
            if size or end != len(raw):
                raise ValueError("Invalid PNG end")
            chunks.append(kind)
            break
        elif kind not in (b"pHYs", b"gAMA", b"sRGB", b"cHRM", b"tRNS"):
            raise ValueError("Unsupported PNG chunk")
        chunks.append(kind)
        offset = end
    if not chunks or chunks[-1] != b"IEND" or not compressed:
        raise ValueError("Incomplete PNG")
    expected = height * (1 + width * channels)
    try:
        decoder = zlib.decompressobj()
        pixels = decoder.decompress(bytes(compressed), expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid PNG pixels") from exc
    if len(pixels) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError("Invalid PNG pixel size")
    if any(pixels[i] > 4 for i in range(0, expected, 1 + width * channels)):
        raise ValueError("Invalid PNG filter")


def image_from_file(path):
    if path.stat().st_size > MAX_IMAGE:
        raise ValueError("Image is too large")
    raw = path.read_bytes()
    validate_png(raw)
    return base64.b64encode(raw).decode("ascii")


def coordinate(obj):
    x, y = obj.get("x"), obj.get("y")
    if (
        type(x) is not int
        or type(y) is not int
        or not 0 <= x <= BOUNDS[0]
        or not 0 <= y <= BOUNDS[1]
    ):
        raise ValueError("Position outside the grid")
    return x, y


def validate_document(doc, *, draft=False):
    fields = {
        "version",
        "id",
        "name",
        "width",
        "nodes",
        "scenery",
    }
    if not isinstance(doc, dict) or set(doc) not in (fields, fields | {"theme"}):
        raise ValueError("Invalid track fields")
    if (
        type(doc["version"]) is not int
        or doc["version"] not in (1, 2)
        or not valid_id(doc["id"])
        or (doc["version"] == 2) != ("theme" in doc)
    ):
        raise ValueError("Unsupported track format")
    if doc["version"] == 2 and doc["theme"] not in THEMES:
        raise ValueError("Unknown city theme")
    name = doc["name"]
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32 or not name.isprintable():
        raise ValueError("Use a track name up to 32 characters")
    if type(doc["width"]) is not int or not 100 <= doc["width"] <= 180:
        raise ValueError("Road width must be 100 to 180")
    nodes, scenery = doc["nodes"], doc["scenery"]
    if not isinstance(nodes, list) or not (0 if draft else 4) <= len(nodes) <= 80:
        raise ValueError("Add 4 to 80 road points")
    positions = []
    for node in nodes:
        if not isinstance(node, dict) or set(node) != {"x", "y", "kind", "gate", "start"}:
            raise ValueError("Invalid road point")
        x, y = coordinate(node)
        if x % GRID or y % GRID or node["kind"] not in KINDS:
            raise ValueError("Road points must use the grid")
        if type(node["gate"]) is not bool or type(node["start"]) is not bool:
            raise ValueError("Invalid checkpoint")
        if node["kind"] == "junction" and (node["gate"] or node["start"]):
            raise ValueError("Place checkpoints away from junctions")
        positions.append((x, y))
    if not draft:
        if sum(n["start"] for n in nodes) != 1 or sum(n["gate"] for n in nodes) < 2:
            raise ValueError("Set one start and at least two checkpoints")
        if any(n["start"] and n["gate"] for n in nodes):
            raise ValueError("Start and checkpoint must be separate")
        count = len(nodes)
        for i, a in enumerate(positions):
            b = positions[(i + 1) % count]
            if a == b or (a[0] != b[0] and a[1] != b[1]):
                raise ValueError(f"Segment {i + 1}: connect points horizontally or vertically")
            prev = positions[i - 1]
            if (prev[0] == a[0] == b[0] or prev[1] == a[1] == b[1]) and (
                (a[0] - prev[0]) * (b[0] - a[0]) + (a[1] - prev[1]) * (b[1] - a[1]) < 0
            ):
                raise ValueError(f"Segment {i + 1}: road cannot double back")
            for j in range(i + 2, count):
                if i == 0 and j == count - 1:
                    continue
                c, e = positions[j], positions[(j + 1) % count]
                if max(min(a[0], b[0]), min(c[0], e[0])) <= min(
                    max(a[0], b[0]), max(c[0], e[0])
                ) and max(min(a[1], b[1]), min(c[1], e[1])) <= min(
                    max(a[1], b[1]), max(c[1], e[1])
                ):
                    if max(min(a[0], b[0]), min(c[0], e[0])) != min(
                        max(a[0], b[0]), max(c[0], e[0])
                    ) or max(min(a[1], b[1]), min(c[1], e[1])) != min(
                        max(a[1], b[1]), max(c[1], e[1])
                    ):
                        raise ValueError(f"Segments {i + 1}/{j + 1}: road segments cannot overlap")
                    shared = set((a, b)) & set((c, e))
                    if len(shared) != 1:
                        raise ValueError(
                            f"Segments {i + 1}/{j + 1}: cross roads at a junction point"
                        )
                    point = shared.pop()
                    if any(
                        nodes[k]["kind"] != "junction"
                        for k in range(count)
                        if positions[k] == point
                    ):
                        raise ValueError("Mark crossing points as junctions")
    if not isinstance(scenery, list) or len(scenery) > 120:
        raise ValueError("Too much scenery")
    total = 0
    for item in scenery:
        if not isinstance(item, dict) or set(item) != {"x", "y", "kind", "rotation", "image"}:
            raise ValueError("Invalid scenery")
        coordinate(item)
        if (
            item["kind"] not in SCENERY
            or type(item["rotation"]) is not int
            or item["rotation"] not in range(4)
        ):
            raise ValueError("Invalid scenery type or rotation")
        if item["kind"] == "image":
            total += len(png_bytes(item["image"]))
        elif item["image"] is not None:
            raise ValueError("Unexpected image")
    if total > 2 * 1024 * 1024:
        raise ValueError("Track images exceed 2 MB")
    if len(json.dumps(doc).encode()) > MAX_FILE:
        raise ValueError("Track file is too large")
    return doc


def compile_track(doc):
    validate_document(doc)
    nodes = doc["nodes"]
    start = next(i for i, node in enumerate(nodes) if node["start"])
    nodes = nodes[start:] + nodes[:start]
    path, gates = [], []
    for i, node in enumerate(nodes):
        point = Vector2(node["x"], node["y"])
        before = Vector2(nodes[i - 1]["x"], nodes[i - 1]["y"]) - point
        after = Vector2(nodes[(i + 1) % len(nodes)]["x"], nodes[(i + 1) % len(nodes)]["y"]) - point
        radius = min(before.length(), after.length(), 60 if node["kind"] == "curve" else 18)
        radius = min(radius, before.length() / 3, after.length() / 3)
        if node["kind"] == "junction" or node["gate"] or node["start"]:
            radius = 0
        if radius:
            a, b = point + before.normalize() * radius, point + after.normalize() * radius
            for j in range(7):
                t = j / 6
                p = a * ((1 - t) ** 2) + point * (2 * t * (1 - t)) + b * (t * t)
                if j == 3 and (node["start"] or node["gate"]):
                    gates.append(len(path))
                path.append(p)
        else:
            if node["start"] or node["gate"]:
                gates.append(len(path))
            path.append(point)
    track = Track(doc["name"].strip(), int(doc["id"][7:15], 16), doc["width"], path, doc["id"])
    track.gate_indices = gates
    track.scenery = doc["scenery"]
    track.theme = doc.get("theme")
    return track


def read_document(path, *, draft=False):
    if path.stat().st_size > MAX_FILE:
        raise ValueError("Track file is too large")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return validate_document(doc, draft=draft)
    except (TypeError, KeyError, UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid track file") from exc


def write_document(path, doc, *, draft=False):
    validate_document(doc, draft=draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def track_directory(settings_path):
    return settings_path.parent / "tracks"


def saved_tracks(directory):
    if not directory.exists():
        return [], []
    docs, errors = [], []
    for path in sorted(directory.glob("*.json"))[:200]:
        try:
            doc = read_document(path)
            if path.stem != doc["id"]:
                raise ValueError("Track ID does not match filename")
            docs.append(doc)
        except (OSError, ValueError) as exc:
            errors.append(f"{path.name}: {exc}")
    return sorted(docs, key=lambda d: d["name"].casefold()), errors
