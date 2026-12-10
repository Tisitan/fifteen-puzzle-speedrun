# 15-Puzzle Speedrun Solver

[![15-Puzzle Speedrun: Fastest Optimal Solver Wins](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![Rank](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/Tisitan/fifteen-puzzle-speedrun/rank.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![Reward](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/Tisitan/fifteen-puzzle-speedrun/reward.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)

A fast, 100% exact pure Python 3.13 standard-library canonical optimal 15-puzzle solver (`D, L, R, U` move order) built for [15-Puzzle Speedrun: Fastest Optimal Solver Wins](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af) on [make.fun](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af).

## Algorithm

`main.py` solves batches of up to 64 solvable 4x4 15-puzzle boards (`<= 30` optimal moves, one 16-integer board per line) with zero third-party dependencies:

1. **Zero-Startup Fast Path & Raw-Byte Deduplication**: Answers all `0..2` move boards directly from a raw-byte `FAST_ANSWERS` table without initializing search tables, and caches repeated boards per file directly on stripped raw line bytes.
2. **Unified Incremental MD + Linear Conflict + Disjoint Last-Move IDA\***: Precomputes a patience-sort exact linear-conflict table (`2 * (m - LIS)`), reverse-free `MOVES` tables in strict `D, L, R, U` order, and O(1) `LM12_CAP` / `LM15_CAP` disjoint last-move caps.
3. **Slack-Gated Transposition Table & Lazy Canonical Goal-Ball MITM**: Lazily builds a canonical `D < L < R < U` reverse-BFS goal ball (`R = 7`, 414 states in `0.14 ms`) for deep boards (`bound >= 24`) and enables L1-resident transposition pruning on high-slack searches (`bound - h0 >= 4`).
4. **Minimal Runtime Overhead**: Direct `posix` raw-byte file I/O (zero `os`/`codecs` imports), `gc.disable()`, and `posix._exit(0)`.

## Usage

```bash
MAKEFUN_INPUT_DIR=/path/to/in MAKEFUN_OUTPUT_DIR=/path/to/out python3 main.py
```

## Verification & Local Benchmarks

- **Accuracy**: **0 mismatches** across **8,060** board evaluations against an independent heuristic-free bidirectional-BFS oracle and pure-Manhattan IDA* verifier (5 official dev files / 28 boards, 10 modeled hidden profiles / 240 boards, 3 hard stress & tie-break files / 100 boards, plus exhaustive verification of all **7,692** states with `d* <= 11`), official Node 22 scorer (`18/18`), and `python:3.13-slim` Docker sandbox (`--network none --cpus 1 --memory 1024m`) with byte-identical double-run determinism.
- **Local Subprocess Net CPU** (11 interleaved rounds vs `pass` null control, CPython 3.13.18):
  - Dev suite (5 cases, 28 boards): **`11.20 ms`** trimmed mean
  - Modeled hidden suite (10 cases, 240 boards): **`69.14 ms`** trimmed mean (max single-case wall `36.07 ms` vs `800 ms` cap)
  - Hard stress suite (3 cases, 100 boards): **`49.94 ms`** trimmed mean

## License

MIT — see [LICENSE](LICENSE).
