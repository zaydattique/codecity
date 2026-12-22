"""Bake original body drawings and aggregate maps. Run from a development install."""

import hashlib
from pathlib import Path

from gullyshift.garage import Appearance
from gullyshift.gl_renderer import Mesh
from gullyshift.materials import asphalt
from gullyshift.meshpack import encode
from gullyshift.vehicle_geometry import DIMENSIONS, body


def main():
    dest = Path(__file__).resolve().parents[1] / "assets"

    def write(name, data):
        (dest / name).write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), name)

    for i in range(len(DIMENSIONS)):
        write(f"body-{i}.gsm", encode(body(Mesh(), Appearance(body=i)).weld()))
    write("aggregate.rgba", asphalt())


if __name__ == "__main__":
    main()
