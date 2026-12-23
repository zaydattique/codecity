"""GSM1. Little-endian packed GL array streams, no object deserialisation."""

import math
import struct
import sys
import zlib
from array import array

from gullyshift.resources import resource_root

HEADER = struct.Struct("<4sII")


def encode(mesh):
    if sys.byteorder != "little":
        raise ValueError("Use a little-endian build host")
    return HEADER.pack(b"GSM1", len(mesh.vertices) // 12, len(mesh.indices)) + zlib.compress(
        mesh.vertices.tobytes() + mesh.indices.tobytes(), 9
    )


def decode(data, mesh):
    if len(data) < HEADER.size:
        raise ValueError("Missing mesh header")
    magic, n, i = HEADER.unpack_from(data)
    if magic != b"GSM1" or not 0 < n <= 20000 or not 0 < i <= 90000 or i % 3:
        raise ValueError("Invalid counts")
    decoder = zlib.decompressobj()
    size = n * 48 + i * 4
    raw = decoder.decompress(data[HEADER.size :], size + 1)
    if len(raw) != size or not decoder.eof or decoder.unused_data:
        raise ValueError("Damaged mesh")
    mesh.vertices = array("f", raw[: n * 48])
    mesh.indices = array("I", raw[n * 48 :])
    if sys.byteorder != "little":
        mesh.vertices.byteswap()
        mesh.indices.byteswap()
    if max(mesh.indices) >= n or not all(map(math.isfinite, mesh.vertices)):
        raise ValueError("Invalid mesh")
    return mesh


def load(mesh, appearance):
    from gullyshift.garage import PAINTS

    path = resource_root() / "assets" / f"body-{appearance.body}.gsm"
    with path.open("rb") as stream:
        decode(stream.read(1400001), mesh)
    if appearance.paint:
        default = array("f", (c / 255 for c in PAINTS[0]))
        tint = array("f", (c / 255 for c in appearance.color))
        for i in range(6, len(mesh.vertices), 12):
            if mesh.vertices[i : i + 3] == default:
                mesh.vertices[i : i + 3] = tint
    return mesh
