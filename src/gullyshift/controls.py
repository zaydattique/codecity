"""Validated, independently bindable keyboard controls."""

import json

import pygame

ACTIONS = ("accelerate", "left", "right", "brake", "drift", "nitro", "camera", "rear")
DEFAULTS = (
    (
        pygame.K_w,
        pygame.K_a,
        pygame.K_d,
        pygame.K_s,
        pygame.K_SPACE,
        pygame.K_LSHIFT,
        pygame.K_c,
        pygame.K_v,
    ),
    (
        pygame.K_UP,
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_DOWN,
        pygame.K_RCTRL,
        pygame.K_RSHIFT,
        pygame.K_PERIOD,
        pygame.K_SLASH,
    ),
)
ALLOWED = frozenset(
    list(range(pygame.K_a, pygame.K_z + 1))
    + list(range(pygame.K_0, pygame.K_9 + 1))
    + [
        pygame.K_UP,
        pygame.K_DOWN,
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_SPACE,
        pygame.K_LSHIFT,
        pygame.K_RSHIFT,
        pygame.K_LCTRL,
        pygame.K_RCTRL,
        pygame.K_LALT,
        pygame.K_RALT,
        pygame.K_PERIOD,
        pygame.K_SLASH,
    ]
    + [getattr(pygame, f"K_KP{i}") for i in range(10)]
) - {pygame.K_r}


def defaults():
    return [dict(zip(ACTIONS, keys, strict=True)) for keys in DEFAULTS]


def validate(bindings):
    if not isinstance(bindings, list) or len(bindings) != 2:
        raise ValueError("Invalid controls")
    keys = []
    for player in bindings:
        if not isinstance(player, dict) or set(player) != set(ACTIONS):
            raise ValueError("Invalid actions")
        for value in player.values():
            if type(value) is not int or value not in ALLOWED:
                raise ValueError("Unsupported key")
            keys.append(value)
    if len(set(keys)) != len(keys):
        raise ValueError("Key already assigned")


def load_controls(path):
    if not path.exists():
        return defaults()
    try:
        if path.stat().st_size > 4096:
            raise ValueError("Controls file is too large")
        bindings = json.loads(path.read_text(encoding="utf-8"))
        validate(bindings)
        return bindings
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"Could not load controls: {exc}") from exc


def save_controls(path, bindings):
    validate(bindings)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(bindings, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def input_for(bindings, player, keys, single=False):
    from gullyshift.physics import Input

    b = bindings[player]

    def pressed(action):
        if keys[b[action]]:
            return True
        aliases = {
            "accelerate": pygame.K_UP,
            "left": pygame.K_LEFT,
            "right": pygame.K_RIGHT,
            "brake": pygame.K_DOWN,
            "nitro": pygame.K_RSHIFT,
        }
        return bool(
            single
            and player == 0
            and b == defaults()[0]
            and action in aliases
            and keys[aliases[action]]
        )

    return Input(
        float(pressed("accelerate")),
        float(pressed("right")) - float(pressed("left")),
        pressed("brake"),
        pressed("drift"),
        pressed("nitro"),
        pressed("rear"),
    )


class ControlsScreen:
    def __init__(self, bindings):
        self.bindings = bindings
        self.player = 0
        self.row = 0
        self.waiting = False
        self.message = ""

    def key(self, key, path):
        if self.waiting:
            self.waiting = False
            if key == pygame.K_ESCAPE:
                return
            candidate = [dict(b) for b in self.bindings]
            candidate[self.player][ACTIONS[self.row]] = key
        elif key == pygame.K_TAB:
            self.player = 1 - self.player
            return
        elif key in (pygame.K_UP, pygame.K_DOWN):
            self.row = (self.row + (1 if key == pygame.K_DOWN else -1)) % len(ACTIONS)
            return
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self.waiting = True
            self.message = ""
            return
        elif key == pygame.K_r:
            candidate = defaults()
        else:
            return
        try:
            save_controls(path, candidate)
            self.bindings = candidate
            self.message = "Controls saved"
        except (OSError, ValueError) as exc:
            self.message = str(exc)

    def click(self, pos):
        x, y = pos
        if 165 <= y < 165 + len(ACTIONS) * 53 and 64 <= x <= 1204:
            player = int(x >= 654)
            row = int((y - 165) // 53)
            self.player, self.row = player, row
            self.waiting = True
            self.message = ""

    def draw(self, canvas, label):
        from gullyshift import design as d

        canvas.fill(d.CHARCOAL)
        label("Controls", 64, d.WHITE, (64, 35))
        for player in range(2):
            x = 64 + player * 590
            label(
                f"Player {player + 1}", 32, d.ORANGE if player == self.player else d.MUTED, (x, 120)
            )
            for row, action in enumerate(ACTIONS):
                y = 165 + row * 53
                if player == self.player and row == self.row:
                    pygame.draw.rect(canvas, d.PANEL, (x, y, 550, 49))
                    pygame.draw.rect(canvas, d.ORANGE, (x, y, 4, 49))
                label(action.title(), 26, d.WHITE, (x + 16, y + 6))
                label(
                    pygame.key.name(self.bindings[player][action]).upper(),
                    26,
                    d.MUTED,
                    (x + 530, y + 6),
                    "topright",
                )
        label(
            "Press a key"
            if self.waiting
            else "Tab  Player     Arrows  Select     Enter  Bind     R  Reset     Esc  Back",
            22,
            d.ORANGE if self.waiting else d.MUTED,
            (64, 610),
        )
        if self.message:
            label(self.message[:70], 22, d.ORANGE, (64, 650))
