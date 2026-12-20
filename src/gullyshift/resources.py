"""Locate bundled resources in source, installed and frozen builds."""

import base64
import io
import sys
import zlib
from pathlib import Path

import pygame


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    source = Path(__file__).resolve().parents[2]
    if (source / "data" / "canal_ring.json").is_file():
        return source
    return Path(sys.prefix) / "share" / "gullyshift"


def load_font(size: int) -> pygame.font.Font:
    encoded = (resource_root() / "assets" / "barlow-bold.b85").read_bytes().strip()
    raw = zlib.decompress(base64.b85decode(encoded))
    return pygame.font.Font(io.BytesIO(raw), size)
