"""One player's game as the client plays it by itself: the bag, hold, falling and locking."""

from collections import deque

import mino

AHEAD = 10                                  # pieces that are known already, 5 of them seen
REST, DELAYS, FREEZE = 500, 15, 200         # ms, moves, ms (0x4c0750)


class Bag:
    """One of each of the seven in any order, then again (0x4e7840)."""

    def __init__(self, seed):
        self.seed, self.left = seed, []

    def draw(self):
        self.left = self.left or list(range(7))
        self.seed = (self.seed * 214013 + 2531011) & 0xFFFFFFFF     # rand() of its C library
        return self.left.pop((self.seed >> 16 & 0x7FFF) % len(self.left))


class Play:
    """`piece` is the one in the field; None for a moment after it has landed. `last` is the one
    that landed last, `cleared` the kind of its clear, `dropped` its rows of a hard drop."""

    def __init__(self, seed, holds=5):
        self.field, self.bag = mino.empty(), Bag(seed)
        self.next = deque(self.bag.draw() for _ in range(AHEAD))
        self.held, self.holds_left = None, holds
        self.level = 0
        self.over = False
        self.last = self.cleared = None
        self.dropped = self.landed = 0
        self.lines = self.tetrises = self.spins = 0
        self.combo = self.best = self.chain = 0     # chain: tetrises and T-spins one after another
        self._next()

    # ---- pieces come and go

    def _pull(self):
        self.next.append(self.bag.draw())
        return self.next.popleft()

    def _next(self):
        self.freeze = self.fallen = 0
        self.may_hold = True
        self._enter(self._pull())

    def _enter(self, kind):
        """It appears at once, and waits a little before it falls (0x57fd20, 0x580bd0)."""
        self.piece = mino.spawn(kind)
        self.awake = self.grounded = False
        self.lowest = self.rest = self.delays = 0
        self.number, self.was_turned = 0, False
        if not mino.fits(self.field, self.piece):
            self._lose()

    def _lose(self):
        self.piece, self.over = None, True

    def _land(self, rows):
        turn = 0 if rows or not self.was_turned else self.number
        self.last, self.piece, self.dropped = self.piece, None, rows
        self.landed += 1
        twist = mino.spin(self.field, self.last, turn)
        mino.put(self.field, self.last)
        lines = mino.clear(self.field)
        self.cleared = mino.kind(lines, twist, self.chain > 0)
        if lines:
            self.chain = self.chain + 1 if lines == 4 or twist else 0
        self.combo = self.combo + 1 if lines else 0
        self.best = max(self.best, self.combo - 1)
        self.lines += lines
        self.tetrises += lines == 4
        self.spins += twist > 0

    # ---- keys; False: it cannot be done

    def _put_off(self):
        """Moves on the ground put the landing off, but not for ever."""
        if self.grounded:
            self.delays, self.rest = self.delays + 1, 0

    def _go(self, right, down):
        there = self.piece and mino.moved(self.field, self.piece, right, down)
        if there:
            self.piece, self.was_turned = there, False
        return bool(there)

    def move(self, right):
        """-1 or 1 column."""
        gone = self._go(right, 0)
        if gone:
            self._put_off()
        return gone

    def turn(self, clockwise=True):
        there, number = mino.turned(self.field, self.piece, clockwise) if self.piece else (None, 0)
        if there:
            self.piece, self.number, self.was_turned = there, number, True
            self._put_off()
        elif self.piece and not clockwise:
            self.number = 5                 # as the client does (0x4e6ae0)
        return bool(there)

    def hold(self):
        """The first one is free, those that swap count (0x57c25e)."""
        if not self.piece or not self.may_hold or self.held is not None and not self.holds_left:
            return False
        self.may_hold = False
        kind, self.held = self.held, self.piece.type
        if kind is None:
            self._enter(self._pull())
            return True
        self.holds_left -= 1
        kept = self.number, self.was_turned, self.awake, self.grounded, self.lowest
        self._enter(kind)
        self.number, self.was_turned, self.awake, self.grounded, self.lowest = kept
        return True

    def drop(self):
        if not self.piece:
            return False
        top, self.piece = self.piece.y, mino.landed(self.field, self.piece)
        self._land(self.piece.y - top)
        return True

    # ---- time

    def tick(self, ms, soft=None):
        """Once a frame. soft: ms for a row while the key for that is down. What is left of the
        time after a row is lost, as in the original."""
        if self.over:
            return
        if not self.piece:
            self._next()
            return
        woken = not self.awake and soft is not None
        if not self.awake and not woken:
            self.freeze += ms
            self.awake = self.freeze >= FREEZE
            return
        self.awake = True
        if not mino.moved(self.field, self.piece, 0, 1):
            self._lie(ms)
            return
        self.grounded = False
        step = mino.fall(self.level) if soft is None else min(soft, mino.fall(self.level))
        self.fallen = step if woken else self.fallen + ms
        if self.fallen >= step:
            self.fallen = 0
            for _ in range(1 if step else 32):
                if not self._go(0, 1):
                    break

    def _lie(self, ms):
        places = mino.PLACES[self.piece.type]
        row = self.piece.y - mino.SKY + (places[self.piece.rot][0][1] if places else 1)
        if not self.grounded and row > self.lowest:
            self.lowest, self.rest, self.delays = row, 0, 0
        else:
            self.rest += ms
            if self.rest >= REST or self.delays >= DELAYS:
                self._land(0)
        self.grounded = True

    def garbage(self, rows, hole):
        """It pushes the piece up if that is in the way (0x57f470)."""
        for _ in range(rows):
            if self.over:
                break
            if not mino.rise(self.field, hole):
                self._lose()
            elif self.piece and not mino.fits(self.field, self.piece):
                self.piece = self.piece._replace(y=self.piece.y - 1)
                if any(y < 0 for _, y in mino.cells(self.piece)):
                    self._lose()
