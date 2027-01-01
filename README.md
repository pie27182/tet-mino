# tet-mino

미노: the field and the pieces of Hangame Tetris 1.3.4. How they turn, fall, lock and clear, what a clear is worth and
sends, and how a game is written down.

**Here:** all that is true of a field, whoever plays on it. **Not here:** what a game brings its players ([naegong]),
messages ([hgwire]), pictures. Items, maps, and the modes Race, Survival and Painting are still missing.

Python 3.10 or later, and nothing else.

```python
import mino

field, piece = mino.empty(), mino.spawn(0)                # a T
piece, number = mino.turned(field, piece, clockwise=True) # which of the five tries fitted
piece = mino.landed(field, piece)
mino.put(field, piece)
print(mino.write(piece))                                  # T1e1
print(mino.read("I0a1T0e1+2c").count)                     # ValueError, if the rules do not allow it
```

| | |
|---|---|
| `mino/tables.json` | the pieces, where they go as they turn, rows sent, points, the speed of a level |
| `mino/__init__.py` | the field, what a clear is worth, moves as text |
| `mino/play.py` | one player's game with its clock: the bag, hold, falling and locking |
| `test.py` | `python3 -m unittest`; with `TET4=/path/Tet4.exe` also the tables against the original's own |

The tables are data, so that another language need not repeat them, and they are the original's: numbers such as
0x643550 are the addresses in `Tet4.exe` where a rule was read.

## Moves

`T2d1` is the T turned twice clockwise, its left end in column d, its lowest cell in row 1.
`+3e` is three rows of garbage with the hole in column e. A game is its moves without spaces:
`I0a1T0e1+2c...` Reading checks that every piece fits, lies on something, and can have come from bags
of seven with one on hold. It does not check that there was a way to get it there, nor the time.

A part of [tet-pcbang](https://github.com/pie27182/tet-pcbang), which has the map and [the rules for changes][rules].

[naegong]: https://github.com/pie27182/tet-naegong
[hgwire]: https://github.com/pie27182/tet-hgwire
[rules]: https://github.com/pie27182/tet-pcbang/blob/main/CONTRIBUTING.md
