"""python3 -m unittest                      the rules by themselves
TET4=/path/Tet4.exe python3 -m unittest  and the tables against the original's own"""

import os
import random
import struct
import unittest
from pathlib import Path

import mino
from mino.play import Play


def best(play):
    """Where its piece leaves the fewest gaps below it, and lies low."""
    def cost(piece):
        taken = mino.cells(mino.landed(play.field, piece))
        gaps = sum((x, y + 1) not in taken and mino.free(play.field, x, y + 1) for x, y in taken)
        return 4 * gaps - sum(y for _, y in taken)
    there = (play.piece._replace(rot=rot, x=x, y=17) for rot in range(4) for x in range(-2, 10))
    return min((piece for piece in there if mino.fits(play.field, piece)), key=cost,
               default=play.piece)


class Rules(unittest.TestCase):
    def test_a_game_can_be_written_down_and_read_again(self):
        lines = 0
        for seed in range(20):
            dice, play, moves = random.Random(seed), Play(seed), ""
            while not play.over and play.landed < 200:
                if not play.piece:
                    play.tick(16)
                    continue
                want, landed = best(play), play.landed
                while play.piece.rot != want.rot and play.turn(dice.random() < .5):
                    pass
                while play.piece.x != want.x and play.move(1 if want.x > play.piece.x else -1):
                    pass
                if dice.random() < .1:
                    play.hold()
                while play.landed == landed and not play.over:
                    play.tick(16, 0) if dice.random() < .9 else play.drop()
                if play.landed != landed:
                    moves += mino.write(play.last)
                if not play.over and dice.random() < .05:
                    hole = dice.randrange(mino.COLS)
                    play.garbage(2, hole)
                    moves += mino.write_rise(2, hole)
            tally = mino.read(moves)
            self.assertEqual((tally.field, tally.lines, tally.tetrises, tally.best),
                             (play.field, play.lines, play.tetrises, play.best))
            lines += play.lines
        self.assertGreater(lines, 200)

    def test_moves_that_cannot_be(self):
        for moves, wrong in (("I0a1I0e1", "'I0e1' at 4: no bag"), ("I0a2", "at 0: it hangs"),
                             ("I0h1", "at 0: there is no room"), ("I0a1T4a1", "at 4: not a move"),
                             ("I0a01", "at 0: not a move"), ("+41a", "at 0: there are not"),
                             ("O0a1+39cI0a1", "at 8: the game was over")):
            with self.assertRaisesRegex(ValueError, wrong):
                mino.read(moves)

    def test_a_t_turned_into_its_place(self):
        field = mino.empty()
        field[39] = [1, 1, 1, 1, 0, 1, 1, 1, 1, 1]
        field[38] = [1, 1, 1, 0, 0, 0, 1, 1, 1, 1]
        field[37] = [0, 0, 0, 1, 0, 0, 0, 0, 0, 0]
        piece, number = mino.turned(field, mino.Piece(0, 1, 3, 37), True)
        self.assertEqual((piece, number), (mino.Piece(0, 2, 3, 37), 1))
        self.assertEqual(mino.spin(field, piece, number), 2)
        mino.put(field, piece)
        self.assertEqual(mino.clear(field), 2)
        self.assertEqual(mino.kind(2, 2, False), 6)

    def test_what_a_clear_is_worth(self):
        self.assertEqual([mino.kind(4, 0, True), mino.kind(0, 2, False), mino.kind(2, 2, True)],
                         [4, 11, 9])
        self.assertEqual([mino.sent(3, 2, 0), mino.sent(3, 2, 200), mino.sent(9, 2, 90)], [4, 6, 6])
        self.assertEqual(mino.sent_by_combo(4, 2, 0), 1)
        self.assertEqual(mino.points(3, 1, 3), 1800)


@unittest.skipUnless("TET4" in os.environ, "TET4 does not say where Tet4.exe is")
class Original(unittest.TestCase):
    def setUp(self):
        self.exe = Path(os.environ["TET4"]).read_bytes()
        pe = struct.unpack_from("<I", self.exe, 60)[0]
        count, head = struct.unpack_from("<H", self.exe, pe + 6)[0], self.exe[pe + 20]
        self.sections = [struct.unpack_from("<8x4I", self.exe, pe + 24 + head + 40 * i)
                         for i in range(count)]

    def at(self, address, size):
        """What the program has there in memory."""
        for _, begin, length, place in self.sections:
            if begin <= address - 0x400000 < begin + length:
                at = place + address - 0x400000 - begin
                return list(self.exe[at:at + size])

    def test_pieces(self):
        for kind in range(11):
            box = self.at(0x6434A0 + 16 * kind, 16)
            self.assertEqual([(i % 4, i // 4) for i in range(16) if box[i]], mino.BOXES[kind][0])
            places = [n & 255 for rot in mino.PLACES[kind] for place in rot for n in place]
            self.assertEqual(self.at(0x643550 + 40 * kind, 40), places)

    def test_what_is_sent(self):
        for players in range(2, 7):
            sent = [mino.sent(kind, players, 0) for kind in range(15)]
            usual = self.at(0x6433C8 + 7 * (players - 2), 7)
            self.assertEqual(usual, sent[0:4] + sent[5:8])
            self.assertEqual(self.at(0x6433E4 + 4 * players, 2), [sent[4], sent[14]])
            self.assertEqual(self.at(0x6433E5 + 4 * players, 3), sent[8:11])
            self.assertEqual(self.at(0x643400 + 11 * (players - 2), 11),
                             [mino.sent_by_combo(combo, players, 0) for combo in range(11)])


if __name__ == "__main__":
    unittest.main()
