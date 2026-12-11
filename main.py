"""15-Puzzle Speedrun: Exact Canonical Optimal Solver (Python 3.13 Standard Library).

IDA* over Manhattan distance plus exact 8-line linear conflict, exploring moves in
canonical D < L < R < U order so the first solution found at the optimal bound is the
required answer.  The eight line codes are plain integers updated by one addition per
affected line, the board is backtracked with two writes, the 48 moves form a pre-wired
cyclic edge graph, and dfs returns the move string it found.  All I/O goes through posix.
"""

import posix

GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0)
GROW = (-1, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3)
GCOL = (-1, 0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2)
P5 = (1, 5, 25, 125)

# Disjoint Last-Move eligibility caps against the row-2 and column-2 line conflicts
LM12_CAP = (8, 8, 8, 8, 8, 8, 8, 8, 1, 1, 1, 8, 0, 0, 0, 0)
LM15_CAP = (8, 8, 1, 0, 8, 8, 1, 0, 8, 8, 1, 0, 8, 8, 8, 0)

# Exact O(1) raw-byte answers for all 7 boards within 0..2 moves of GOAL
FAST_ANSWERS = {
    b"1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 0": b"",
    b"1 2 3 4 5 6 7 8 9 10 11 0 13 14 15 12": b"D",
    b"1 2 3 4 5 6 7 8 9 10 11 12 13 14 0 15": b"R",
    b"1 2 3 4 5 6 7 0 9 10 11 8 13 14 15 12": b"DD",
    b"1 2 3 4 5 6 7 8 9 10 0 12 13 14 11 15": b"DR",
    b"1 2 3 4 5 6 7 8 9 10 0 11 13 14 15 12": b"RD",
    b"1 2 3 4 5 6 7 8 9 10 11 12 13 0 14 15": b"RR",
}

TOK_INT = {
    b"0": 0, b"1": 1, b"2": 2, b"3": 3, b"4": 4, b"5": 5, b"6": 6, b"7": 7,
    b"8": 8, b"9": 9, b"10": 10, b"11": 11, b"12": 12, b"13": 13, b"14": 14, b"15": 15,
}

# Blank deltas in canonical D, L, R, U order; a move's reverse direction is 3 - d.
MOVES = ((0, b"D", 4), (1, b"L", -1), (2, b"R", 1), (3, b"U", -4))

_TABLES = None


def _init_tables():
    # Exact linear conflict over a base-5 line code: slot digit 0 means "this cell holds
    # a tile that does not belong to the line", 1..4 is its home rank there.  The value
    # is 2 * (members - longest increasing run of member ranks).
    lc5 = [0] * 625
    r5 = range(5)
    for a in r5:
        for b in r5:
            if b and b == a:
                continue
            for c in r5:
                if c and (c == a or c == b):
                    continue
                for d in r5:
                    if d and (d == a or d == b or d == c):
                        continue
                    m = 0
                    t0 = t1 = t2 = t3 = 9
                    for x in (a, b, c, d):
                        if x:
                            m += 1
                            if x <= t0:
                                t0 = x
                            elif x <= t1:
                                t1 = x
                            elif x <= t2:
                                t2 = x
                            else:
                                t3 = x
                    if m > 1:
                        lc5[a + 5 * b + 25 * c + 125 * d] = (
                            m - (t0 < 9) - (t1 < 9) - (t2 < 9) - (t3 < 9)) << 1

    # 48 directed edges z -> nz wired into a cyclic graph.  Each edge carries the
    # Manhattan delta table, the two line-code deltas, and the outgoing edges of nz with
    # the reverse move removed.  Line indices are 16..23 of the state array (rows then
    # columns) and 24 is a scratch slot for "no conflict line changes".
    out = []
    for z in range(16):
        r, c = z >> 2, z & 3
        row = []
        for d, ch, dl in MOVES:
            nz = z + dl
            if not 0 <= nz < 16 or abs((nz >> 2) - r) + abs((nz & 3) - c) != 1:
                continue
            nr, nc = nz >> 2, nz & 3
            vert = dl & 3 == 0
            a1 = 20 + c if vert else 16 + r
            mdd = [0] * 16
            a1d = [0] * 16
            a2i = [24] * 16
            a2d = [0] * 16
            for t in range(1, 16):
                gr, gc = GROW[t], GCOL[t]
                mdd[t] = abs(gr - r) + abs(gc - c) - abs(gr - nr) - abs(gc - nc)
                if vert:
                    if gc == c:
                        a1d[t] = (gr + 1) * (P5[r] - P5[nr])
                    if gr == r:
                        a2i[t] = 16 + r
                        a2d[t] = (gc + 1) * P5[c]
                    elif gr == nr:
                        a2i[t] = 16 + nr
                        a2d[t] = -(gc + 1) * P5[c]
                else:
                    if gr == r:
                        a1d[t] = (gc + 1) * (P5[c] - P5[nc])
                    if gc == c:
                        a2i[t] = 20 + c
                        a2d[t] = (gr + 1) * P5[r]
                    elif gc == nc:
                        a2i[t] = 20 + nc
                        a2d[t] = -(gr + 1) * P5[r]
            row.append([ch, nz, mdd,
                        list(zip([a1] * 16, [a1d] * 16, a2i, [a2d] * 16)), d, None])
        out.append(row)
    for row in out:
        for e in row:
            e[5] = tuple(x for x in out[e[1]] if x[4] != 3 - e[4])
    for row in out:
        for e in row:
            del e[4]
    return tuple(lc5), tuple(tuple(row) for row in out)


def solve_board(st):
    global _TABLES
    bp0 = md0 = p12_0 = p15_0 = 0
    S = list(st) + [0] * 9
    for i, t in enumerate(st):
        if t:
            r, c = i >> 2, i & 3
            gr, gc = GROW[t], GCOL[t]
            md0 += abs(gr - r) + abs(gc - c)
            if gr == r:
                S[16 + r] += (gc + 1) * P5[c]
            if gc == c:
                S[20 + c] += (gr + 1) * P5[r]
            if t == 12:
                p12_0 = i
            elif t == 15:
                p15_0 = i
        else:
            bp0 = i
    if not md0:
        return b""
    if _TABLES is None:
        _TABLES = _init_tables()
    LC5, out = _TABLES
    h0 = md0 + sum(map(LC5.__getitem__, S[16:24]))
    lm12 = LM12_CAP
    lm15 = LM15_CAP
    bound = h0 + (2 if lm12[p12_0] > LC5[S[18]] and lm15[p15_0] > LC5[S[22]] else 0)

    while True:
        # Search-local names are bound as defaults so the hot loop reads fast locals.
        # S[0:16] is the board, S[16:24] the eight line codes, S[24] a scratch slot; the
        # blank cell is never rewritten to 0 because it is never read (the only board
        # read is the tile in the destination cell).  dfs returns the move string it
        # found, or False, so there is no path array and no result cell.
        def dfs(rem, h, z, edges, p12, p15, S=S, LC5=LC5, lm12=lm12, lm15=lm15):
            for ch, nz, mdd, lci, nxt in edges:
                t = S[nz]
                nh = h + mdd[t]
                a1, a1d, a2, a2d = lci[t]
                o1 = S[a1]
                o2 = S[a2]
                ov = LC5[o2]
                if nh - 2 > rem or (nh > rem and not ov):
                    continue
                n1 = o1 + a1d[t]
                n2 = o2 + a2d[t]
                nh += LC5[n2] - ov
                if nh > rem:
                    continue
                if not nh:
                    return ch
                S[a1] = n1
                S[a2] = n2
                S[z] = t
                n12 = z if t == 12 else p12
                n15 = z if t == 15 else p15
                if nh == rem and lm12[n12] > LC5[S[18]] and lm15[n15] > LC5[S[22]]:
                    S[a1] = o1
                    S[a2] = o2
                    S[nz] = t
                    continue
                sfx = dfs(rem - 1, nh, nz, nxt, n12, n15)
                if sfx:
                    return ch + sfx
                S[a1] = o1
                S[a2] = o2
                S[nz] = t
            return False

        sfx = dfs(bound - 1, h0, bp0, out[bp0], p12_0, p15_0)
        if sfx:
            return sfx
        bound += 2


def main():
    env = posix.environ
    ind = env.get(b"MAKEFUN_INPUT_DIR", b"/input") + b"/"
    outd = env.get(b"MAKEFUN_OUTPUT_DIR", b"/output") + b"/"
    tok = TOK_INT.__getitem__
    for fn in sorted(f for f in posix.listdir(ind) if f.endswith(b".in")):
        fd = posix.open(ind + fn, posix.O_RDONLY)
        raw = b""
        while chunk := posix.read(fd, 1 << 16):
            raw += chunk
        posix.close(fd)
        cache = FAST_ANSWERS.copy()
        ans = []
        for line in raw.splitlines():
            s = line.strip()
            if not s:
                continue
            a = cache.get(s)
            if a is None:
                a = solve_board(tuple(map(tok, s.split())))
                cache[s] = a
            ans.append(a)
        data = b"\n".join(ans) + b"\n"
        fd = posix.open(outd + fn[:-3] + b".out",
                        posix.O_WRONLY | posix.O_CREAT | posix.O_TRUNC, 0o644)
        while data:
            data = data[posix.write(fd, data):]
        posix.close(fd)


if __name__ == "__main__":
    main()
    posix._exit(0)
