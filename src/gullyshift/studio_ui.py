"""Grid editor, file dialogs and history for Track Studio."""

import copy
import re
import uuid
from pathlib import Path

import pygame
from pygame import Vector2

from gullyshift import design as d
from gullyshift.studio_data import (
    BOUNDS,
    GRID,
    THEMES,
    compile_track,
    image_from_file,
    new_document,
    read_document,
    saved_tracks,
    write_document,
)

TOOLS = (
    "Road",
    "Curve",
    "Junction",
    "Start",
    "Checkpoint",
    "Barrier",
    "Market",
    "Wall",
    "Lamp",
    "Image",
    "Move",
    "Delete",
)
ACTIONS = ("Undo", "Redo", "Validate", "Save", "Load", "Import", "Export", "Test Drive")
VIEW = pygame.Rect(20, 100, 920, 540)


class Studio:
    def __init__(self, directory):
        self.directory = directory
        self.doc = new_document()
        self.saved = copy.deepcopy(self.doc)
        self.undo = []
        self.redo = []
        self.tool = 0
        self.rotation = 0
        self.selected = None
        self.center = Vector2(BOUNDS) / 2
        self.zoom = 0.34
        self.modal = ""
        self.text = ""
        self.options = []
        self.choice = 0
        self.message = ""
        self.pending = None
        self.drag = None
        self.draft_path = directory.parent / "studio-draft.json"
        self.invalid_segments = set()
        if self.draft_path.exists():
            try:
                self.doc = read_document(self.draft_path, draft=True)
                self.message = "Recovered unsaved draft"
            except (ValueError, OSError) as exc:
                self.message = f"Could not recover draft: {exc}"

    def autosave(self):
        try:
            if self.dirty:
                write_document(self.draft_path, self.doc, draft=True)
            else:
                self.draft_path.unlink(missing_ok=True)
        except (OSError, ValueError) as exc:
            self.message = f"Draft not saved: {exc}"

    def choose_theme(self):
        self.modal = "theme"
        self.dialog_title = "City theme"
        self.choice = THEMES.index(self.doc["theme"]) if "theme" in self.doc else 0

    def apply_theme(self):
        theme = THEMES[self.choice]
        self.change(lambda: self.doc.update(version=2, theme=theme))
        self.close_modal()
        self.message = "Draw a closed route or press F2 for a starter circuit"

    def starter(self):
        if self.doc["nodes"]:
            self.message = "Starter circuit requires an empty route"
            return
        positions = ((320, 320), (960, 320), (1440, 320), (1440, 1120), (960, 1120), (320, 1120))

        def build():
            self.doc["nodes"] = [
                {"x": x, "y": y, "kind": "curve", "start": i == 0, "gate": i in (1, 4)}
                for i, (x, y) in enumerate(positions)
            ]

        self.change(build)
        self.message = "Starter circuit ready. F5 test, Ctrl+S save."

    def auto_gates(self):
        nodes = self.doc["nodes"]
        if len(nodes) < 4:
            self.message = "Draw at least four connected points first"
            return

        def mark():
            for i, node in enumerate(nodes):
                node.update(start=i == 0, gate=i in (len(nodes) // 3, 2 * len(nodes) // 3))

        if any(nodes[i]["kind"] == "junction" for i in (0, len(nodes) // 3, 2 * len(nodes) // 3)):
            self.message = "Move planned gates away from junctions"
            return
        self.change(mark)
        self.message = "Start and checkpoints set"

    @property
    def dirty(self):
        return self.doc != self.saved

    def change(self, fn):
        old = copy.deepcopy(self.doc)
        fn()
        if self.doc != old:
            self.undo.append(old)
            self.undo = self.undo[-80:]
            self.redo.clear()
            self.message = ""
            self.invalid_segments.clear()
            self.autosave()

    def history(self, redo=False):
        src, dst = (self.redo, self.undo) if redo else (self.undo, self.redo)
        if src:
            dst.append(copy.deepcopy(self.doc))
            self.doc = src.pop()
            self.selected = None
            self.message = ""
            self.invalid_segments.clear()
            self.autosave()

    def screen_point(self, pos):
        return Vector2(VIEW.center) + (Vector2(pos) - self.center) * self.zoom

    def world_point(self, pos):
        return self.center + (Vector2(pos) - Vector2(VIEW.center)) / self.zoom

    def nearest(self, pos):
        best = None
        distance = 28 / self.zoom
        for group in ("nodes", "scenery"):
            for i, item in enumerate(self.doc[group]):
                dist = Vector2(item["x"], item["y"]).distance_to(pos)
                if dist < distance:
                    best, distance = (group, i), dist
        return best

    def place(self, pos):
        pos = Vector2(pos)
        if not 0 <= pos.x <= BOUNDS[0] or not 0 <= pos.y <= BOUNDS[1]:
            self.message = "Select a point inside the grid"
            return
        tool = TOOLS[self.tool]
        node_pos = tuple(round(v / GRID) * GRID for v in pos)
        near = self.nearest(pos)
        if tool in ("Road", "Curve", "Junction"):
            if len(self.doc["nodes"]) >= 80:
                self.message = "Road point limit reached"
                return
            kind = tool.lower()
            if self.doc["nodes"] and node_pos == (
                self.doc["nodes"][-1]["x"],
                self.doc["nodes"][-1]["y"],
            ):
                return

            def add():
                if kind == "junction":
                    for node in self.doc["nodes"]:
                        if (
                            (node["x"], node["y"]) == node_pos
                            and not node["gate"]
                            and not node["start"]
                        ):
                            node["kind"] = "junction"
                self.doc["nodes"].append(
                    {
                        "x": node_pos[0],
                        "y": node_pos[1],
                        "kind": kind,
                        "gate": False,
                        "start": not self.doc["nodes"],
                    }
                )

            self.change(add)
        elif tool in ("Start", "Checkpoint"):
            if not near or near[0] != "nodes":
                self.message = "Select a road point"
                return
            node = self.doc["nodes"][near[1]]
            if node["kind"] == "junction":
                self.message = "Choose a point away from junctions"
                return

            def mark():
                if tool == "Start":
                    for n in self.doc["nodes"]:
                        n["start"] = n is node
                    node["gate"] = False
                elif not node["start"]:
                    node["gate"] = not node["gate"]

            self.change(mark)
        elif tool in ("Move", "Delete"):
            if tool == "Delete":
                if near:
                    self.change(lambda: self.doc[near[0]].pop(near[1]))
                    if self.selected == near:
                        self.selected = None
            elif self.selected is None:
                self.selected = near
                self.message = "Choose destination" if near else "Select an object"
            else:
                group, index = self.selected
                if index >= len(self.doc[group]):
                    self.selected = None
                    return
                dest = node_pos if group == "nodes" else (round(pos.x), round(pos.y))

                def move():
                    self.doc[group][index].update(x=dest[0], y=dest[1])

                self.change(move)
                self.selected = None
        elif tool == "Image":
            if len(self.doc["scenery"]) >= 120:
                self.message = "Scenery limit reached"
                return
            self.pending = (round(pos.x), round(pos.y), self.rotation)
            self.prompt("Image", "PNG file path", "")
        else:
            if len(self.doc["scenery"]) >= 120:
                self.message = "Scenery limit reached"
                return
            self.change(
                lambda: self.doc["scenery"].append(
                    {
                        "x": round(pos.x),
                        "y": round(pos.y),
                        "kind": tool.lower(),
                        "rotation": self.rotation,
                        "image": None,
                    }
                )
            )

    def rotate(self):
        if self.selected and self.selected[0] == "scenery":
            index = self.selected[1]
            if index < len(self.doc["scenery"]):
                self.change(
                    lambda: self.doc["scenery"][index].update(
                        rotation=(self.doc["scenery"][index]["rotation"] + 1) % 4
                    )
                )
                return
        self.rotation = (self.rotation + 1) % 4
        self.message = f"Rotation {self.rotation * 90}°"

    def prompt(self, modal, title, initial):
        self.modal, self.dialog_title, self.text = modal, title, initial
        pygame.key.start_text_input()

    def close_modal(self):
        self.modal = ""
        pygame.key.stop_text_input()

    def action(self, action):
        if action in ("Undo", "Redo"):
            self.history(action == "Redo")
        elif action == "Save":
            self.prompt("name", "Track name", self.doc["name"])
        elif action == "Load":
            docs, errors = saved_tracks(self.directory)
            self.options = [None] + docs
            self.choice = 0
            self.modal = "load"
            self.dialog_title = "Load Track"
            self.message = f"{len(errors)} invalid saved files" if errors else ""
        elif action in ("Import", "Export"):
            self.prompt(action.lower(), f"{action} JSON path", "")
        elif action in ("Validate", "Test Drive"):
            try:
                track = compile_track(self.doc)
                if action == "Test Drive":
                    return track
                self.message = "Track is valid"
                self.invalid_segments.clear()
            except ValueError as exc:
                self.message = str(exc)
                match = re.match(r"Segments? ([0-9]+)(?:/([0-9]+))?", self.message)
                self.invalid_segments = (
                    {int(n) - 1 for n in match.groups() if n} if match else set()
                )
        return None

    def open_document(self, doc):
        self.doc = doc
        self.saved = copy.deepcopy(doc)
        self.undo.clear()
        self.redo.clear()
        self.selected = None
        self.autosave()
        self.message = "Track loaded" if doc["nodes"] else "New track"
        self.close_modal()

    def submit(self):
        mode, value = self.modal, self.text.strip()
        try:
            if mode == "name":
                if not value or len(value) > 32 or not value.isprintable():
                    raise ValueError("Use a name up to 32 characters")
                candidate = copy.deepcopy(self.doc)
                candidate["name"] = value
                destination = self.directory / (candidate["id"] + ".json")
                if not destination.exists() and len(list(self.directory.glob("*.json"))) >= 200:
                    raise ValueError("The library holds up to 200 tracks")
                write_document(destination, candidate)
                self.change(lambda: self.doc.update(name=value))
                self.saved = copy.deepcopy(self.doc)
                self.autosave()
                self.message = "Track saved"
            elif mode == "title":
                if not value or len(value) > 32 or not value.isprintable():
                    raise ValueError("Use a name up to 32 characters")
                self.change(lambda: self.doc.update(name=value))
            elif mode == "import":
                doc = read_document(Path(value).expanduser())
                doc["id"] = "custom_" + uuid.uuid4().hex

                if self.dirty:
                    self.pending = doc
                    self.modal, self.dialog_title = (
                        "import_replace",
                        "Replace current track? Y / Esc",
                    )
                    pygame.key.stop_text_input()
                    return

                def replace():
                    self.doc = doc

                self.change(replace)
                self.selected = None
                self.message = "Imported. Save to keep this track."
            elif mode == "export":
                compile_track(self.doc)
                path = Path(value).expanduser()
                if not value or path.suffix.lower() != ".json":
                    raise ValueError("Choose a .json file path")
                if path.exists():
                    self.pending = path
                    self.modal = "overwrite"
                    self.dialog_title = "Replace existing file?"
                    pygame.key.stop_text_input()
                    return
                write_document(path, self.doc)
                self.message = "Track exported"
            elif mode == "image":
                encoded = image_from_file(Path(value).expanduser())
                x, y, rotation = self.pending
                self.change(
                    lambda: self.doc["scenery"].append(
                        {"x": x, "y": y, "rotation": rotation, "kind": "image", "image": encoded}
                    )
                )
                self.pending = None
                self.message = "Image placed"
            elif mode == "width":
                width = int(value)
                if not 100 <= width <= 180:
                    raise ValueError("Width must be 100 to 180")
                self.change(lambda: self.doc.update(width=width))
        except (OSError, ValueError) as exc:
            self.message = str(exc)[:90]
            return
        self.close_modal()

    def key(self, event):
        if self.modal:
            if event.type == pygame.TEXTINPUT:
                if self.modal not in ("load", "leave", "overwrite"):
                    self.text = (self.text + event.text)[:512]
                return
            if event.type != pygame.KEYDOWN:
                return
            key = event.key
            if key == pygame.K_ESCAPE:
                self.close_modal()
                self.message = ""
            elif self.modal == "theme":
                if key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
                    self.choice = (
                        self.choice + (1 if key in (pygame.K_DOWN, pygame.K_RIGHT) else -1)
                    ) % len(THEMES)
                elif key == pygame.K_RETURN:
                    self.apply_theme()
            elif self.modal == "load":
                if key in (pygame.K_UP, pygame.K_DOWN):
                    self.choice = (self.choice + (1 if key == pygame.K_DOWN else -1)) % len(
                        self.options
                    )
                elif key == pygame.K_RETURN:
                    doc = self.options[self.choice]
                    replacement = copy.deepcopy(doc) if doc else new_document()
                    if self.dirty:
                        self.pending = replacement
                        self.modal, self.dialog_title = "replace", "Discard changes? Y / Esc"
                    else:
                        self.open_document(replacement)
            elif self.modal == "help":
                if key in (pygame.K_RETURN, pygame.K_F1):
                    self.close_modal()
            elif self.modal in ("leave", "overwrite", "replace", "import_replace"):
                if key == pygame.K_y:
                    if self.modal == "leave":
                        self.doc = copy.deepcopy(self.saved)
                        self.autosave()
                        self.close_modal()
                        return "exit"
                    if self.modal == "replace":
                        self.open_document(self.pending)
                        return
                    if self.modal == "import_replace":
                        replacement = self.pending
                        self.change(lambda: setattr(self, "doc", replacement))
                        self.selected = None
                        self.message = "Imported. Save to keep this track."
                        self.close_modal()
                        return
                    try:
                        write_document(self.pending, self.doc)
                        self.message = "Track exported"
                    except OSError as exc:
                        self.message = str(exc)[:90]
                    self.close_modal()
            elif key == pygame.K_a and event.mod & pygame.KMOD_CTRL:
                self.text = ""
            elif key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif key == pygame.K_RETURN:
                self.submit()
            return
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        ctrl = bool(event.mod & pygame.KMOD_CTRL)
        if key == pygame.K_ESCAPE:
            if self.dirty:
                self.modal, self.dialog_title = "leave", "Discard unsaved changes? Y / Esc"
            else:
                return "exit"
        elif ctrl and key in (pygame.K_z, pygame.K_y):
            self.history(key == pygame.K_y)
        elif ctrl and key == pygame.K_s:
            self.action("Save")
        elif ctrl and key == pygame.K_o:
            self.action("Load")
        elif key == pygame.K_TAB:
            self.tool = (self.tool + (-1 if event.mod & pygame.KMOD_SHIFT else 1)) % len(TOOLS)
            self.selected = None
        elif key == pygame.K_SPACE:
            self.place(self.center)
        elif key == pygame.K_F6:
            self.action("Validate")
        elif key == pygame.K_F2:
            self.starter()
        elif key == pygame.K_F3:
            self.choose_theme()
        elif key == pygame.K_F4:
            self.auto_gates()
        elif key == pygame.K_F5:
            return self.action("Test Drive")
        elif key == pygame.K_F1:
            self.modal, self.dialog_title = "help", "Studio Controls"
        elif key == pygame.K_r:
            self.rotate()
        elif key == pygame.K_HOME:
            self.center, self.zoom = Vector2(BOUNDS) / 2, 0.34
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
            self.center += Vector2(
                int(key == pygame.K_RIGHT) - int(key == pygame.K_LEFT),
                int(key == pygame.K_DOWN) - int(key == pygame.K_UP),
            ) * (40 / self.zoom)
        elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_MINUS):
            self.zoom = max(0.25, min(1.5, self.zoom * (1.25 if key != pygame.K_MINUS else 0.8)))

    def mouse(self, event, pos):
        if self.modal:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.modal == "load":
                row = int((pos[1] - 230) // 30)
                first = max(0, self.choice - 8)
                if 0 <= row < 10 and first + row < len(self.options):
                    self.choice = first + row
            return
        if event.type == pygame.MOUSEWHEEL:
            if VIEW.collidepoint(pos):
                anchor = self.world_point(pos)
                self.zoom = max(0.25, min(1.5, self.zoom * 1.2**event.y))
                self.center += anchor - self.world_point(pos)
            return
        if event.type == pygame.MOUSEBUTTONUP and event.button == 2:
            self.drag = None
        if event.type == pygame.MOUSEMOTION and self.drag is not None:
            self.center -= (Vector2(pos) - self.drag) / self.zoom
            self.drag = Vector2(pos)
        if event.type != pygame.MOUSEBUTTONDOWN:
            return
        if event.button == 2 and VIEW.collidepoint(pos):
            self.drag = Vector2(pos)
        elif event.button == 1:
            x, y = pos
            if VIEW.collidepoint(pos):
                self.place(self.world_point(pos))
            elif 20 <= x <= 110 and 64 <= y <= 95:
                self.choose_theme()
            elif 110 < x <= 225 and 64 <= y <= 95:
                self.starter()
            elif 225 < x <= 420 and 64 <= y <= 95:
                self.auto_gates()
            elif 955 <= x <= 1260 and 100 <= y < 580:
                self.tool = min(len(TOOLS) - 1, int((y - 100) // 40))
                self.selected = None
            elif 955 <= x <= 1260 and 588 <= y < 638:
                self.rotate()
            elif 1030 <= x <= 1260 and 20 <= y <= 80:
                self.modal, self.dialog_title = "help", "Studio Controls"
            elif 20 <= x <= 940 and 20 <= y <= 80:
                if x > 670:
                    self.prompt("width", "Road width", str(self.doc["width"]))
                else:
                    self.prompt("title", "Track name", self.doc["name"])
            elif 20 <= x <= 1260 and 652 <= y <= 712:
                index = min(7, int((x - 20) // 155))
                return self.action(ACTIONS[index])

    def draw(self, canvas, label):
        canvas.fill(d.CHARCOAL)
        label("Track Studio", 42, d.WHITE, (20, 20))
        label(self.doc["name"] + (" *" if self.dirty else ""), 32, d.ORANGE, (360, 24))
        label(f"Width {self.doc['width']}", 22, d.MUTED, (800, 32))
        label("F1  Controls", 22, d.MUTED, (1110, 32))
        theme_names = ("Lahore", "Karachi", "Islamabad", "Murree")
        theme = theme_names[THEMES.index(self.doc["theme"])] if "theme" in self.doc else "Classic"
        label(f"F3 {theme}  |  F2 Starter  |  F4 Checkpoints", 22, d.MUTED, (20, 70))
        canvas.set_clip(VIEW)
        pygame.draw.rect(canvas, d.PANEL, VIEW)
        for x in range(0, BOUNDS[0] + 1, GRID):
            a, b = self.screen_point((x, 0)), self.screen_point((x, BOUNDS[1]))
            pygame.draw.line(canvas, d.LINE, a, b)
        for y in range(0, BOUNDS[1] + 1, GRID):
            a, b = self.screen_point((0, y)), self.screen_point((BOUNDS[0], y))
            pygame.draw.line(canvas, d.LINE, a, b)
        nodes = self.doc["nodes"]
        if len(nodes) > 1:
            pts = [self.screen_point((n["x"], n["y"])) for n in nodes]
            pygame.draw.lines(
                canvas,
                (76, 82, 82),
                len(nodes) > 3,
                pts,
                max(2, round(self.doc["width"] * self.zoom)),
            )
            pygame.draw.lines(canvas, d.ORANGE, len(nodes) > 3, pts, 2)
            for i in self.invalid_segments:
                if i < len(pts):
                    pygame.draw.line(canvas, (235, 70, 61), pts[i], pts[(i + 1) % len(pts)], 6)
        for i, node in enumerate(nodes):
            pos = self.screen_point((node["x"], node["y"]))
            color = d.ORANGE if node["start"] else d.WHITE if node["gate"] else d.MUTED
            if node["kind"] == "road":
                pygame.draw.rect(canvas, color, (round(pos.x) - 4, round(pos.y) - 4, 8, 8))
            elif node["kind"] == "junction":
                pygame.draw.circle(canvas, color, pos, 8, 2)
                pygame.draw.line(canvas, color, pos - Vector2(6, 0), pos + Vector2(6, 0), 2)
                pygame.draw.line(canvas, color, pos - Vector2(0, 6), pos + Vector2(0, 6), 2)
            else:
                pygame.draw.circle(canvas, color, pos, 5)
            if self.selected == ("nodes", i):
                pygame.draw.circle(canvas, d.ORANGE, pos, 12, 2)
        for i, item in enumerate(self.doc["scenery"]):
            pos = self.screen_point((item["x"], item["y"]))
            color = d.ORANGE if item["kind"] == "barrier" else d.MUTED
            if item["kind"] == "lamp":
                pygame.draw.circle(canvas, color, pos, 5, 2)
            elif item["kind"] == "image":
                pygame.draw.polygon(
                    canvas,
                    color,
                    [
                        pos + Vector2(0, -7),
                        pos + Vector2(7, 0),
                        pos + Vector2(0, 7),
                        pos + Vector2(-7, 0),
                    ],
                    2,
                )
            else:
                axis = Vector2(1, 0).rotate(item["rotation"] * 90) * 7
                side = Vector2(-axis.y, axis.x) * (0.75 if item["kind"] == "market" else 0.3)
                pygame.draw.polygon(
                    canvas,
                    color,
                    [pos - axis - side, pos + axis - side, pos + axis + side, pos - axis + side],
                    0 if item["kind"] == "barrier" else 2,
                )
            if self.selected == ("scenery", i):
                pygame.draw.circle(canvas, d.ORANGE, pos, 12, 2)
        center = Vector2(VIEW.center)
        pygame.draw.line(canvas, d.MUTED, center - Vector2(8, 0), center + Vector2(8, 0))
        pygame.draw.line(canvas, d.MUTED, center - Vector2(0, 8), center + Vector2(0, 8))
        canvas.set_clip(None)
        for i, tool in enumerate(TOOLS):
            y = 100 + 40 * i
            if self.tool == i:
                pygame.draw.rect(canvas, d.PANEL, (955, y, 305, 38))
                pygame.draw.rect(canvas, d.ORANGE, (955, y, 4, 38))
            label(tool, 26, d.WHITE if self.tool == i else d.MUTED, (969, y + 3))
        label(f"Rotate  {self.rotation * 90}°  R", 22, d.ORANGE, (969, 596))
        for i, action in enumerate(ACTIONS):
            x = 20 + 155 * i
            pygame.draw.rect(canvas, d.ORANGE if i == 7 else d.PANEL, (x, 652, 148, 56))
            label(action, 26, d.CHARCOAL if i == 7 else d.WHITE, (x + 74, 680), "center")
        if self.message:
            pygame.draw.rect(canvas, d.CHARCOAL, (20, 602, 920, 38))
            label(self.message[:85], 22, d.ORANGE, (28, 606))
        if self.modal:
            pygame.draw.rect(canvas, d.CHARCOAL, (260, 165, 760, 390))
            pygame.draw.rect(canvas, d.ORANGE, (260, 165, 5, 390))
            label(self.dialog_title, 32, d.WHITE, (290, 180))
            if self.modal == "load":
                first = max(0, self.choice - 8)
                for j, doc in enumerate(self.options[first : first + 10]):
                    label(
                        doc["name"] if doc else "New track",
                        22,
                        d.ORANGE if first + j == self.choice else d.MUTED,
                        (290, 230 + j * 30),
                    )
            elif self.modal == "theme":
                for i, name in enumerate(theme_names):
                    label(name, 32, d.ORANGE if i == self.choice else d.WHITE, (290, 230 + i * 58))
            elif self.modal == "help":
                for i, line in enumerate(
                    (
                        "Road, Curve, Junction  Add points in route order",
                        "F2 Starter circuit   F3 City theme   F4 Set gates",
                        "Move  Select then place     Delete  Remove",
                        "R  Rotate scenery     Wheel  Zoom",
                        "Arrows Pan  Tab Tool  Space Place  Ctrl+Z / Y History",
                        "Ctrl+S Save  Ctrl+O Load  F5 Test Drive  F6 Validate",
                    )
                ):
                    label(line, 22, d.MUTED, (290, 230 + i * 38))
            elif self.modal not in ("leave", "overwrite", "replace", "import_replace"):
                label(self.text[-55:] + "|", 26, d.ORANGE, (290, 270))
            if self.message:
                label(self.message[:65], 18, d.ORANGE, (290, 510))
            label("Enter  Confirm     Esc  Back", 18, d.MUTED, (290, 530))
