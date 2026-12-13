# 15-Puzzle Speedrun Solver

[![15-Puzzle Speedrun: Fastest Optimal Solver Wins](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![Rank](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/Tisitan/fifteen-puzzle-speedrun/rank.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![Reward](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/Tisitan/fifteen-puzzle-speedrun/reward.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)

This Python 3.13 solver finds the alphabetically first shortest sequence of blank moves for each board. It uses only the standard library.

## Usage

Put one `*.in` file in the input directory with one board per line. Each board contains 16 space-separated integers in row-major order, with zero for the blank. The contest guarantees 1 to 64 solvable boards and at most 30 moves per solution.

```bash
MAKEFUN_INPUT_DIR=/path/to/in MAKEFUN_OUTPUT_DIR=/path/to/out python3.13 -P -s main.py
```

The directories default to `/input` and `/output`. The matching `*.out` file contains one line per board, including an empty line for a solved board. Identical input lines share a cached result.

## Why the search is exact

Each move changes the Manhattan distance of the numbered tiles by exactly one. If the initial distance is `M`, a solution with `s` moves away from home has length `M + 2s`. The solver tries increasing values of `s` and explores moves in `D, L, R, U` order. An immediate reversal cannot occur in a shortest solution.

**Linear conflicts.** Tiles that stay in their home row must keep their relative order. Of the `n` tiles already in that row, at least `n - LIS` must leave, where `LIS` is the length of their longest increasing subsequence by goal column. The same argument applies to columns. Row departures are vertical and column departures horizontal, so their counts add without overlap. Call the total `C`.

**Final move.** The last move brings tile 12 up from the bottom row or tile 15 left from the rightmost column. If exactly `C` moves away remain, the final tile must already be on that far side or be able to leave its home line as part of a minimum set of departures. The latter requires a longest increasing subsequence that omits the tile. Both tiles have the largest rank in their respective lines, so the minimum last rank of a longest subsequence tells us whether such a subsequence exists.

**Pruning.** With `s` moves away left and `E` eligible final tiles, the solver requires `3 * (s - C) + E > 0` before the final step. Since `0 <= E <= 2`, this rejects a deficit or a tight bound with no eligible ending. Once `s` reaches zero, a simpler search follows only moves that reduce Manhattan distance and preserves a possible ending until the last move. These tests preserve every shortest solution, so the first solution is canonical.

The search updates base-five row and column codes in place. A move can change the conflict count of only the line a tile enters or leaves. The parallel line keeps its order.

## Local verification

The official worktree grader awarded 100/100 on five examples and reproduced the results byte for byte. The solver agreed with heuristic-free breadth-first search and a separate Manhattan-only IDA* on 124,208 distinct boards, including all 122,707 states within 15 moves of the goal.

The figures below are local CPU milliseconds per suite on CPython 3.13.5. Each case started a fresh process with `-P -s` on one CPU. Runs of the original solver, this solver and a `pass` control were randomly interleaved. Each estimate drops one high and one low suite time and subtracts the median control time. The modeled result averages five seeded versions of the published ten-case profile. The sealed tests and grader hardware may give different results.

| Suite | Rounds | Original (`6c91f08`) | Updated |
| --- | ---: | ---: | ---: |
| 5 public cases, 28 boards | 61 | 5.56 | 3.92 |
| 10 modeled cases, 240 boards | 17 per seed | 38.36 | 24.68 |
| 4 stress cases, 160 boards at depths 28–30 | 9 | 446.21 | 283.22 |

## License

MIT — see [LICENSE](LICENSE).
