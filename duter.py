# Copyright 2025 Orion Verstraelen and Toon Verstraelen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License,
# or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
"""Territory Duel

Idea list
---------
- [x] Show player, steps and health of both players at the bottom of the game.
      Also show who is the active player
- [ ] Custom player names
- [ ] Create a menu to enter names of players, start game or quit.
- [ ] Simpler and easier to estimate formula for number of steps.
- [x] Both players different controls.
- [ ] Entering your enemy's territory takes double steps?
- [ ] Entering your own territory takes half steps?
- Power ups:
  - [ ] boost that takes no steps but shoots you 10 blocks ahead.
  - [ ] restore health
  - [ ] grow current territory by one block in all directions (not diagonally)
  - [ ] other player can't enter your territory next turn
"""

import sys
from time import time

import pyxel as px

# Tiles
PLAYER1 = (0, 0)
LAND1 = (8, 0)
WIN1 = (0, 8)
LOSE1 = (8, 8)
PLAYER2 = (16, 0)
LAND2 = (24, 0)
WIN2 = (16, 8)
LOSE2 = (24, 8)
WATER = (16, 16)
LAVA0 = (0, 16)
LAVA1 = (0, 24)
LAVA2 = (8, 16)
LAVA3 = (8, 24)
LAVAS = (LAVA0, LAVA1, LAVA2, LAVA3)

# Other constants
ARENA_WIDTH = 20
ARENA_HEIGHT = 15
TEXT_HEIGHT = 30
TILE = 8


def ctext(x, y, lines: list[str], col: int):
    ytext = y - len(lines) * (px.FONT_HEIGHT + 1) / 2
    for line in lines:
        xtext = x - len(line) * px.FONT_WIDTH / 2
        px.text(xtext, ytext, line, col)
        ytext += px.FONT_HEIGHT + 1


class Arena:
    def __init__(self):
        self.world = {}

    def __getitem__(self, key):
        return self.world[key]

    def __setitem__(self, key, value):
        self.world[key] = value
        x, y = key
        px.images[1].blt(x * TILE, y * TILE, 0, *value, TILE, TILE)

    def fill(self, land):
        world = {key: value in LAVAS or value == land for key, value in self.world.items()}
        captured = fill_algo(world, ARENA_WIDTH, ARENA_HEIGHT)
        for x, y in captured:
            self[x, y] = land

    def compute_steps(self, land):
        num_land = sum(1 for value in self.world.values() if value == land)
        return px.ceil(num_land**0.5)


def fill_algo(world, width, height, *, debug=False):
    # Make todo list
    todo = set()
    for x in range(1, width - 1):
        todo.add((x, 1))
        todo.add((x, height - 2))
    for y in range(2, height - 2):
        todo.add((1, y))
        todo.add((width - 2, y))
    if debug:
        # Debug drawing
        for x in range(width):
            for y in range(height):
                px.images[1].circ(
                    x * TILE + TILE / 2,
                    y * TILE + TILE / 2,
                    2,
                    7 if world[(x, y)] else 0,
                )
        for x, y in todo:
            px.images[1].circ(x * TILE + TILE / 2, y * TILE + TILE / 2, 1, 3)
    # Work on todo list until all are done
    while len(todo) > 0:
        x, y = todo.pop()
        if world[(x, y)]:
            continue
        world[(x, y)] = True
        for dx, dy in (+1, 0), (-1, 0), (0, +1), (0, -1):
            if not world[(x + dx, y + dy)]:
                todo.add((x + dx, y + dy))
    # Return keys of world that has False values
    return [key for key, value in world.items() if not value]


def test_fill_algo_3x3():
    world = {}
    for x in range(3):
        for y in range(3):
            world[(x, y)] = True
    world[(1, 1)] = False
    assert fill_algo(world, 3, 3) == []


def test_fill_algo_5x5():
    world = {}
    for x in range(5):
        for y in range(5):
            world[(x, y)] = True
    world[(2, 2)] = False
    assert fill_algo(world, 5, 5) == [(2, 2)]


class PlayerConfig:
    def __init__(self, name):
        self.name = name


class Player:
    def __init__(self, arena, config, x, y, normal, land, win, lose):
        self.arena = arena
        self.config = config
        self.x = x
        self.y = y
        self.character = normal
        self.land = land
        self.win = win
        self.lose = lose
        self.steps = 1
        self.health = 100

    def draw(self):
        px.blt(self.x * TILE, self.y * TILE, 0, *self.character, TILE, TILE)

    def move(self, dx, dy, other):
        if self.steps > 0:
            x = (self.x + dx) % ARENA_WIDTH
            if x < 1 or x > ARENA_WIDTH - 2:
                return
            y = (self.y + dy) % ARENA_HEIGHT
            if y < 1 or y > ARENA_HEIGHT - 2:
                return
            if x == other.x and y == other.y:
                return
            self.x = x
            self.y = y
            self.steps -= 1
            self.arena[x, y] = self.land

    def update_health(self):
        if self.health > 0:
            if (
                self.x >= 2
                and self.x <= ARENA_WIDTH - 3
                and self.y >= 2
                and self.y <= ARENA_HEIGHT - 3
            ):
                return
            self.health -= 1


class Screen:
    """Base class for all screens.

    Subclasses must override updated and draw.
    When update returns a new screen object, it will replace the current one.
    """

    def __init__(self, app):
        self.app = app

    def update(self):
        raise NotImplementedError

    def draw(self):
        raise NotImplementedError


class Menu(Screen):
    def update(self):
        if px.btn(px.KEY_P):
            return Game(self.app)
        if px.btn(px.KEY_1):
            return NameEntry(self.app, 0)
        if px.btn(px.KEY_2):
            return NameEntry(self.app, 1)
        if px.btn(px.KEY_Q):
            sys.exit()
        if px.btn(px.KEY_C):
            return Credits(self.app)

    def draw(self):
        px.cls(0)
        cases = [
            ("p", "to play"),
            ("1", "to name player 1"),
            ("2", "to name player 2"),
            ("c", "for credits"),
            ("q", "to quit"),
        ]
        margin = 4
        size1 = 12
        size2 = max(len(text) for _, text in cases) * px.FONT_WIDTH + 8
        box_width = size1 + size2 + 3 * margin
        box_height = size1 * len(cases) + margin * (len(cases) + 1)
        x = (ARENA_WIDTH * TILE - box_width) / 2
        y = (ARENA_HEIGHT * TILE + TEXT_HEIGHT - box_height) / 2
        px.rect(x, y, box_width, box_height, 7)
        x += margin
        y += margin
        for letter, text in cases:
            px.rect(x, y, size1, size1, 0)
            px.rect(x + size1 + margin, y, size2, size1, 0)
            x += 4
            y += 3
            px.text(x, y, letter, 7)
            px.text(x + size1 + margin, y, text, 7)
            x -= 4
            y += size1 + margin - 3


class Game(Screen):
    def __init__(self, app):
        super().__init__(app)
        self.arena = Arena()
        self.players = (
            Player(self.arena, self.app.configs[0], 4, 7, PLAYER1, LAND1, WIN1, LOSE1),
            Player(self.arena, self.app.configs[1], 15, 7, PLAYER2, LAND2, WIN2, LOSE2),
        )
        self.active_index = 0
        px.load("duter.pyxres")
        for x in range(1, ARENA_WIDTH - 1):
            for y in range(1, ARENA_HEIGHT - 1):
                self.arena[x, y] = WATER
        self.draw_lava()
        self.players[0].move(0, 0, self.players[1])
        self.players[1].move(0, 0, self.players[0])
        self.active.maxsteps = 1
        self.active.steps = 1

    @property
    def active(self):
        return self.players[self.active_index]

    @property
    def other(self):
        return self.players[1 - self.active_index]

    def update(self):
        if self.active == self.players[1]:
            up, right, down, left = (
                px.KEY_UP,
                px.KEY_RIGHT,
                px.KEY_DOWN,
                px.KEY_LEFT,
            )
        else:
            up, right, down, left = (px.KEY_W, px.KEY_D, px.KEY_S, px.KEY_A)
        if px.btnp(up, 0, 5):
            self.active.move(0, -1, self.other)
        if px.btnp(right, 0, 5):
            self.active.move(1, 0, self.other)
        if px.btnp(down, 0, 5):
            self.active.move(0, 1, self.other)
        if px.btnp(left, 0, 5):
            self.active.move(-1, 0, self.other)
        self.other.steps = self.arena.compute_steps(self.other.land)
        if (
            px.btnp(px.KEY_SPACE, 0, 0) and self.active.steps < self.active.maxsteps
        ) or self.active.steps == 0:
            self.arena.fill(self.active.land)
            if self.arena[(self.other.x, self.other.y)] == self.active.land:
                self.active.character = self.active.win
                self.other.character = self.other.lose
                return GameOver(self.app, self.players)
            else:
                self.active_index = (self.active_index + 1) % 2
                self.active.maxsteps = self.arena.compute_steps(self.active.land)
                self.active.steps = self.active.maxsteps
        self.players[0].update_health()
        self.players[1].update_health()
        if self.players[0].health < 1:
            self.players[0].character = self.players[0].lose
            self.players[1].character = self.players[1].win
            return GameOver(self.app, self.players)
        if self.players[1].health < 1:
            self.players[1].character = self.players[1].lose
            self.players[0].character = self.players[0].win
            return GameOver(self.app, self.players)

    def draw(self):
        if time() > self.lava_time + 1:
            self.draw_lava()
        px.blt(0, 0, 1, 0, 0, px.width, px.height)
        for player in self.players:
            player.draw()
        px.text(
            20,
            ARENA_HEIGHT * TILE + 7,
            f"{self.players[0].config.name}:",
            7,
        )
        px.text(
            80,
            ARENA_HEIGHT * TILE + 7,
            f"{self.players[0].steps}       {self.players[0].health}",
            7,
        )
        px.text(
            20,
            ARENA_HEIGHT * TILE + 17,
            f"{self.players[1].config.name}:",
            7,
        )
        px.text(
            80,
            ARENA_HEIGHT * TILE + 17,
            f"{self.players[1].steps}       {self.players[1].health}",
            7,
        )
        px.blt(68, ARENA_HEIGHT * TILE + 6, 0, 3 * TILE, 3 * TILE, 8, 8)
        px.blt(68, ARENA_HEIGHT * TILE + 16, 0, 3 * TILE, 3 * TILE, 8, 8)
        px.blt(100, ARENA_HEIGHT * TILE + 6, 0, 3 * TILE, 2 * TILE, 8, 8)
        px.blt(100, ARENA_HEIGHT * TILE + 16, 0, 3 * TILE, 2 * TILE, 8, 8)
        arr = self.active_index * 10
        px.blt(8, ARENA_HEIGHT * TILE + 6 + arr, 0, 2 * TILE, 3 * TILE, 8, 8)

    def draw_lava(self):
        for x in range(0, ARENA_WIDTH):
            self.arena[x, 0] = LAVAS[px.rndi(0, 3)]
            self.arena[x, ARENA_HEIGHT - 1] = LAVAS[px.rndi(0, 3)]
        for y in range(0, ARENA_HEIGHT):
            self.arena[0, y] = LAVAS[px.rndi(0, 3)]
            self.arena[ARENA_WIDTH - 1, y] = LAVAS[px.rndi(0, 3)]
        self.lava_time = time()


class GameOver(Screen):
    def __init__(self, app, players):
        super().__init__(app)
        self.players = players

    def update(self):
        if px.btn(px.KEY_P):
            return Game(self.app)
        if px.btn(px.KEY_Q):
            sys.exit()
        if px.btn(px.KEY_M):
            return Menu(self.app)

    def draw(self):
        px.blt(0, 0, 1, 0, 0, px.width, px.height)
        for player in self.players:
            player.draw()
        if self.players[0].character == self.players[0].win:
            msg = [f"{self.players[0].config.name} has won because"]
            if self.players[1].health < 1:
                msg.append(f"{self.players[1].config.name} got cooked.")
            else:
                msg.append(f"he captured {self.players[1].config.name}.")
        if self.players[1].character == self.players[1].win:
            msg = [f"{self.players[1].config.name} has won because"]
            if self.players[0].health < 1:
                msg.append(f"{self.players[0].config.name} got cooked.")
            else:
                msg.append(f"he captured {self.players[0].config.name}.")
        ctext(ARENA_WIDTH * TILE / 2, ARENA_HEIGHT * TILE + 0.4 * TEXT_HEIGHT, msg, 7)
        ctext(
            ARENA_WIDTH * TILE / 2,
            ARENA_HEIGHT * TILE + 24,
            ["p = play again. m = menu. q = quit."],
            7,
        )


class NameEntry(Screen):
    def __init__(self, app, iplayer):
        super().__init__(app)
        self.iplayer = iplayer
        self.name = app.configs[iplayer].name

    def update(self):
        if px.btn(px.KEY_RETURN):
            if len(self.name) > 0:
                self.app.configs[self.iplayer].name = self.name
            return Menu(self.app)
        if px.btnp(px.KEY_BACKSPACE, hold=3):
            self.name = self.name[:-1]
        if len(self.name) < 10:
            for key, char in zip(range(px.KEY_A, px.KEY_Z), "abcdefghijklmnopqrstuvwxyz"):
                if px.btnp(key, hold=3):
                    if len(self.name) == 0:
                        char = char.upper()
                    self.name = self.name + char

    def draw(self):
        px.cls(0)
        ctext(
            ARENA_WIDTH * TILE / 2,
            (ARENA_HEIGHT * TILE + TEXT_HEIGHT) / 2,
            [f"enter the name of player {self.iplayer + 1}", "", self.name],
            7,
        )


CREDITS = """\
Programming and illustration
by Orion Verstraelen.

Testing by
Orion and Toon Verstraelen

Special thanks to
Toon Verstraelen
(for teaching Orion to code)
and Kitao
(for making the game engine Pyxel).

Press M to go back to the menu."""


class Credits(Screen):
    def update(self):
        if px.btn(px.KEY_M):
            return Menu(self.app)

    def draw(self):
        px.cls(0)
        msg = CREDITS.splitlines()
        ctext(ARENA_WIDTH * TILE / 2, (TEXT_HEIGHT + ARENA_HEIGHT * TILE) / 2, msg, 7)


class App:
    def __init__(self):
        px.init(ARENA_WIDTH * TILE, ARENA_HEIGHT * TILE + TEXT_HEIGHT)
        self.configs = [PlayerConfig("Tony"), PlayerConfig("Orion")]
        self.screen = Menu(self)
        px.run(self.update, self.draw)

    def update(self):
        new_screen = self.screen.update()
        if new_screen is not None:
            self.screen = new_screen

    def draw(self):
        self.screen.draw()


if __name__ == "__main__":
    App()
