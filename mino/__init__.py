"""The field and the pieces of Hangame Tetris 1.3.4: how they turn, clear and rise, what a clear
sends, and how a game is written down. Numbers such as 0x643550 are the addresses in Tet4.exe
where a rule was read; the tables of these rules are in tables.json.

A field is a list of 40 rows with 10 cells each, 0 where there is nothing. The first 20 rows are
above what a player sees."""

import json
import re
from collections import namedtuple
from pathlib import Path

TABLES = json.loads(Path(__file__).with_name("tables.json").read_text())
COLS, ROWS, SKY = 10, 40, 20
GARBAGE = 15                                # the tile of a row from below
LETTERS, COLUMNS = "TOILJZS", "abcdefghij"
NOTHING = 15                                # the last of the kinds of clears

Piece = namedtuple("Piece", "type rot x y")     # x, y: where its box begins


def _turns(box):
    """The cells of a box in each of the four rotations, clockwise."""
    rows = box.split()
    for _ in range(4):
        yield [(x, y) for y, row in enumerate(rows) for x, cell in enumerate(row) if cell == "#"]
        rows = ["".join(column) for column in zip(*rows[::-1])]


BOXES = [list(_turns(piece["box"])) for piece in TABLES["pieces"]]      # 0x6434a0
TILES = [piece["tile"] for piece in TABLES["pieces"]]                   # 0x643708
# Where a piece may go as it turns: a place for each of five tries in each rotation. The step is
# the old rotation's place less the new one's. The ten tons never turn (0x643550, 0x4e6530).
PLACES = [TABLES["places"].get(piece["places"]) for piece in TABLES["pieces"]]


# ---- the field

def empty(rows=ROWS):
    return [[0] * COLS for _ in range(rows)]


def spawn(kind):
    """A new piece; one with an empty second row comes a row lower."""
    low = not any(y == 1 for _, y in BOXES[kind][0])
    return Piece(kind, 0, 3 + TABLES["pieces"][kind].get("right", 0), SKY - 2 + low)


def cells(piece):
    return [(piece.x + x, piece.y + y) for x, y in BOXES[piece.type][piece.rot]]


def free(field, x, y):
    return 0 <= x < COLS and 0 <= y < ROWS and not field[y][x]


def fits(field, piece):
    return all(free(field, x, y) for x, y in cells(piece))


def moved(field, piece, right, down):
    """The piece one step away, or None."""
    piece = piece._replace(x=piece.x + right, y=piece.y + down)
    return piece if fits(field, piece) else None


def turned(field, piece, clockwise):
    """The piece turned, and which of its tries fitted, 1 to 5; None, 0 if none did."""
    places, rot = PLACES[piece.type], (piece.rot + (1 if clockwise else 3)) % 4
    tries = zip(places[piece.rot], places[rot]) if places else ()
    for number, ((x, y), (to_x, to_y)) in enumerate(tries, 1):
        there = Piece(piece.type, rot, piece.x + x - to_x, piece.y + y - to_y)
        if fits(field, there):
            return there, number
    return None, 0


def landed(field, piece):
    """The piece where it comes to rest."""
    while below := moved(field, piece, 0, 1):
        piece = below
    return piece


def put(field, piece):
    """Cells that are taken already stay as they are (0x5804f0)."""
    for x, y in cells(piece):
        if free(field, x, y):
            field[y][x] = TILES[piece.type]


def clear(field):
    """Takes the full rows out; how many."""
    rows = [row for row in field if not all(row)]
    lines = len(field) - len(rows)
    field[:] = empty(lines) + rows
    return lines


def rise(field, hole):
    """A row of garbage from below. False: cells were lost at the top."""
    field.append([0 if x == hole else GARBAGE for x in range(COLS)])
    return not any(field.pop(0))


def spin(field, piece, number):
    """2: a T was turned into its place, with this try; 1: a small one; 0: neither."""
    corners = ((piece.x + x, piece.y + y) for x in (0, 2) for y in (0, 2))
    if piece.type or not number or sum(not free(field, x, y) for x, y in corners) < 3:
        return 0
    return 1 if number in (2, 3) and piece.rot != 2 else 2


# ---- what a clear is worth

def kind(lines, spin, again):
    """What was cleared. 0 to 3: one to four lines, 4: four again; 5 to 7: a T-spin with one to
    three, 8 to 10: again; 11, 12: a T-spin without lines, full or small; 13: a small one with a
    line, 14: again; 15: nothing."""
    if not lines:
        return 13 - spin if spin else NOTHING
    if spin == 1 and lines == 1:
        return 14 if again else 13
    if spin:
        return lines + (7 if again else 4)
    return lines - 1 + (lines == 4 and bool(again))


def _more(table, at, players, seconds):
    """From a minute on more is sent, every quarter of a minute. The client multiplies by a float
    and cuts (0x5f14b8); these are the 24 bits of those floats, so that 10 * 1.3 is 12 here, too."""
    if not 2 <= players <= 6:
        return 0
    band = 0 if seconds < 60 else min(int(seconds - 60) // 15 + 1, 6)
    return table[min(players - 2, len(table) - 1)][at] * TABLES["more"][band] >> 23


def sent(kind, players, seconds):
    """Rows for the others, when so many are still in the game (0x6433c8)."""
    return _more(TABLES["sent"], kind, players, seconds)


def sent_by_combo(combo, players, seconds):
    """And for the combo: how many pieces in a row have cleared something (0x643400)."""
    return _more(TABLES["combo"], min(combo, 10), players, seconds)


def points(kind, level, combo):
    """In Single Mode, without the two for each row of a hard drop (0x57da90). Level: from 0."""
    return (TABLES["points"][kind] + max(combo - 1, 0) * 50) * (level + 1)


def level(lines):
    return min(lines // 10, 14)


def fall(level):
    """Ms for a row: (0.8 - 0.007 level) ^ level seconds (0x4c0880)."""
    return TABLES["fall"][min(max(level, 0), 14)]


# ---- a game written down, one move after another, as in chess

MOVE = re.compile(r"(?P<piece>[TOILJZS])(?P<rot>[0-3])(?P<column>[a-j])(?P<row>[1-9][0-9]?)"
                  r"|\+(?P<rows>[1-9][0-9]?)(?P<hole>[a-j])")


def _corner(kind, rot):
    """The first column and the last row that a piece takes in its box."""
    return min(x for x, _ in BOXES[kind][rot]), max(y for _, y in BOXES[kind][rot])


def write(piece):
    """T2d1: the T, turned twice, its left end in column d, its lowest cell in row 1."""
    x, y = _corner(piece.type, piece.rot)
    return f"{LETTERS[piece.type]}{piece.rot}{COLUMNS[piece.x + x]}{ROWS - piece.y - y}"


def write_rise(rows, hole):
    """+3e: three rows of garbage with the hole in column e."""
    return f"+{rows}{COLUMNS[hole]}"


class Tally:
    """What the moves of a game gave."""

    def __init__(self):
        self.field = empty()
        self.count = [0] * 7                # the pieces of each type
        self.lines = self.tetrises = self.garbage = 0
        self.combo = self.best = 0          # best: the longest combo
        self.over = False                   # garbage went over the top: that was the last move

    def from_bags(self):
        """Can the pieces have come from bags of seven, with at most one more on hold?"""
        most = max(self.count)
        return min(self.count) >= most - 2 and sum(n < most - 1 for n in self.count) <= 1

    def piece(self, kind, rot, column, row):
        x, y = _corner(kind, rot)
        piece = Piece(kind, rot, column - x, ROWS - row - y)
        self.count[kind] += 1
        if not self.from_bags():
            return "no bag has that piece"
        if not fits(self.field, piece):
            return "there is no room"
        if moved(self.field, piece, 0, 1):
            return "it hangs in the air"
        put(self.field, piece)
        lines = clear(self.field)
        self.lines += lines
        self.tetrises += lines == 4
        self.combo = self.combo + 1 if lines else 0
        self.best = max(self.best, self.combo - 1)
        return None

    def rise(self, rows, hole):
        if rows > ROWS:
            return "there are not so many rows"
        self.garbage += rows
        self.over = not all(rise(self.field, hole) for _ in range(rows))
        return None


def read(moves):
    """Plays the moves of a game. ValueError: the rules do not allow one of them."""
    tally, at = Tally(), 0
    while at < len(moves):
        move = MOVE.match(moves, at)
        if not move or tally.over:
            wrong = "the game was over" if tally.over else "not a move"
        elif move["piece"]:
            wrong = tally.piece(LETTERS.index(move["piece"]), int(move["rot"]),
                                COLUMNS.index(move["column"]), int(move["row"]))
        else:
            wrong = tally.rise(int(move["rows"]), COLUMNS.index(move["hole"]))
        if wrong:
            raise ValueError(f"{move[0] if move else moves[at:at + 4]!r} at {at}: {wrong}")
        at = move.end()
    return tally
