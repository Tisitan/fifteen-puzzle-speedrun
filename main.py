"""15-Puzzle Speedrun: Exact Canonical Optimal Solver (Python 3.13 Standard Library)."""

import gc
import posix

GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0)
GROW = (-1, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3)
GCOL = (-1, 0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2)

# Disjoint Last-Move eligibility caps against lc[2] (row 2) and lc[6] (col 2)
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

_TABLES = None
_CUR_R = 0
_GOAL_BALL = {GOAL: b""}
_GOAL_LAYERS = [{GOAL: b""}]
_GOAL_FRONT = [(GOAL, 15, -1)]


def _init_tables():
    # Exact Linear Conflict table (2 * (m - LIS)) via patience-sorting tails
    lc = [0] * 4096
    r5 = range(5)
    for a in r5:
        for b in r5:
            if b < 4 and b == a:
                continue
            for c in r5:
                if c < 4 and (c == a or c == b):
                    continue
                for d in r5:
                    if d < 4 and (d == a or d == b or d == c):
                        continue
                    m = 0
                    t0 = t1 = t2 = t3 = 9
                    for x in (a, b, c, d):
                        if x < 4:
                            m += 1
                            if x <= t0:
                                t0 = x
                            elif x <= t1:
                                t1 = x
                            elif x <= t2:
                                t2 = x
                            else:
                                t3 = x
                    if m >= 2:
                        lc[a | (b << 3) | (c << 6) | (d << 9)] = (
                            m - (t0 < 9) - (t1 < 9) - (t2 < 9) - (t3 < 9)
                        ) << 1

    # Unified line descriptors: 0..3 = rows 0..3, 4..7 = cols 0..3
    specs = []
    for r in range(4):
        rs = [GCOL[t] if GROW[t] == r else 4 for t in range(16)]
        b0 = r << 2
        specs.append((
            r, b0, b0 + 1, b0 + 2, b0 + 3,
            tuple(rs), tuple(v << 3 for v in rs), tuple(v << 6 for v in rs), tuple(v << 9 for v in rs),
        ))
    for c in range(4):
        cs = [GROW[t] if GCOL[t] == c else 4 for t in range(16)]
        specs.append((
            c + 4, c, c + 4, c + 8, c + 12,
            tuple(cs), tuple(v << 3 for v in cs), tuple(v << 6 for v in cs), tuple(v << 9 for v in cs),
        ))

    # Precompute moves in strict alphabetical order D(0), L(1), R(2), U(3)
    raw_moves = []
    for bp in range(16):
        br, bc = bp >> 2, bp & 3
        cand = []
        if br < 3:
            cand.append((b"D", bp + 4, 0, 3, True))
        if bc > 0:
            cand.append((b"L", bp - 1, 1, 2, False))
        if bc < 3:
            cand.append((b"R", bp + 1, 2, 1, False))
        if br > 0:
            cand.append((b"U", bp - 4, 3, 0, True))

        mb = []
        for ch, np, d, op, iv in cand:
            nr, nc = np >> 2, np & 3
            mdd = [0] * 16
            lci = [None] * 16
            for t in range(1, 16):
                gr, gc = GROW[t], GCOL[t]
                mdd[t] = abs(gr - br) + abs(gc - bc) - abs(gr - nr) - abs(gc - nc)
                if iv:
                    if gr == br:
                        lci[t] = specs[br]
                    elif gr == nr:
                        lci[t] = specs[nr]
                else:
                    if gc == bc:
                        lci[t] = specs[bc + 4]
                    elif gc == nc:
                        lci[t] = specs[nc + 4]
            mb.append((op, (ch, np, (d << 4) | np, tuple(mdd), tuple(lci))))
        raw_moves.append(mb)

    mflat = tuple(
        tuple(it for op, it in raw_moves[bp] if pd != op)
        for pd in range(5)
        for bp in range(16)
    )

    # Outward Goal-Ball transitions paired with inward canonical move letter & byte code
    outw = []
    for bp in range(16):
        r, c = bp >> 2, bp & 3
        om = []
        if r > 0:
            om.append((bp - 4, b"D", 68))
        if c < 3:
            om.append((bp + 1, b"L", 76))
        if c > 0:
            om.append((bp - 1, b"R", 82))
        if r < 3:
            om.append((bp + 4, b"U", 85))
        outw.append(tuple(om))

    return tuple(lc), tuple(specs), mflat, tuple(outw)


def _grow_goal_ball(want_r):
    global _TABLES, _CUR_R, _GOAL_FRONT
    if _TABLES is None:
        _TABLES = _init_tables()
    outw = _TABLES[3]
    front = _GOAL_FRONT
    for r in range(_CUR_R + 1, want_r + 1):
        prev_l = _GOAL_LAYERS[r - 1]
        prev2_l = _GOAL_LAYERS[r - 2] if r >= 2 else ()
        cur_l = {}
        nxt_f = []
        app = nxt_f.append
        for st, bp, pb in front:
            pu = prev_l[st]
            lst = list(st)
            for nb, ch, co in outw[bp]:
                if nb == pb:
                    continue
                t = lst[nb]
                lst[bp], lst[nb] = t, 0
                ns = tuple(lst)
                lst[nb], lst[bp] = t, 0
                if ns not in prev2_l:
                    old = cur_l.get(ns)
                    if old is None:
                        cur_l[ns] = ch + pu
                        app((ns, nb, bp))
                    elif co < old[0]:
                        cur_l[ns] = ch + pu
        _GOAL_LAYERS.append(cur_l)
        _GOAL_BALL.update(cur_l)
        front = nxt_f
    _GOAL_FRONT = front
    _CUR_R = want_r


def solve_board(st):
    global _TABLES
    ans = _GOAL_BALL.get(st)
    if ans is not None:
        return ans
    if _TABLES is None:
        _TABLES = _init_tables()
    lc_tbl, specs, mflat, _ = _TABLES

    b = list(st)
    bp0 = md0 = p12_0 = p15_0 = 0
    for i, t in enumerate(b):
        if t:
            md0 += abs(GROW[t] - (i >> 2)) + abs(GCOL[t] - (i & 3))
            if t == 12:
                p12_0 = i
            elif t == 15:
                p15_0 = i
        else:
            bp0 = i

    lc = [lc_tbl[s0[b[i0]] | s1[b[i1]] | s2[b[i2]] | s3[b[i3]]] for _, i0, i1, i2, i3, s0, s1, s2, s3 in specs]
    h0 = md0 + sum(lc)
    lm12 = LM12_CAP
    lm15 = LM15_CAP
    bound = h0 + (2 if lm12[p12_0] > lc[2] and lm15[p15_0] > lc[6] else 0)
    if bound <= _CUR_R:
        bound = _CUR_R + 1 + ((_CUR_R + 1 ^ h0) & 1)

    path = [b""] * 32
    mb0 = 64 | bp0

    while True:
        if bound >= 24 and _CUR_R < 7:
            _grow_goal_ball(7)
            ans = _GOAL_BALL.get(st)
            if ans is not None:
                return ans
            if bound <= _CUR_R:
                bound = _CUR_R + 1 + ((_CUR_R + 1 ^ h0) & 1)
                continue

        ru = _CUR_R
        lget = _GOAL_LAYERS[ru].get if ru else None
        if ru and bound - ru == 1:
            for ch, np, _, mdd, _ in mflat[mb0]:
                t = b[np]
                if h0 + mdd[t] - 2 <= ru:
                    b[bp0], b[np] = t, 0
                    suf = lget(tuple(b))
                    b[np], b[bp0] = t, 0
                    if suf is not None:
                        return ch + suf
            bound += 2
            continue

        ett = (bound - h0) >= 4
        tt = {} if ett else None
        tget = tt.get if ett else None
        res = None

        def dfs(g, rem, h, bp, mb, p12, p15):
            nonlocal res
            if ru and rem == ru:
                for ch, np, _, mdd, lci in mflat[mb]:
                    t = b[np]
                    nb = h + mdd[t]
                    if nb > ru:
                        inf = lci[t]
                        if inf is None or nb - 2 > ru or not lc[inf[0]]:
                            continue
                    b[bp], b[np] = t, 0
                    suf = lget(tuple(b))
                    b[np], b[bp] = t, 0
                    if suf is not None:
                        path[g] = ch
                        res = b"".join(path[: g + 1]) + suf
                        return True
                return False

            ctt = ett and g >= 4 and rem >= 2
            for ch, np, nmb, mdd, lci in mflat[mb]:
                t = b[np]
                nh = h + mdd[t]
                inf = lci[t]
                if inf is None:
                    if nh > rem:
                        continue
                    if not nh:
                        path[g] = ch
                        res = b"".join(path[: g + 1])
                        return True
                    b[bp], b[np] = t, 0
                    ln = -1
                else:
                    ln = inf[0]
                    ov = lc[ln]
                    if nh - 2 > rem or (nh > rem and not ov):
                        continue
                    b[bp], b[np] = t, 0
                    _, i0, i1, i2, i3, s0, s1, s2, s3 = inf
                    nv = lc_tbl[s0[b[i0]] | s1[b[i1]] | s2[b[i2]] | s3[b[i3]]]
                    nh += nv - ov
                    if nh > rem:
                        b[np], b[bp] = t, 0
                        continue
                    if not nh:
                        b[np], b[bp] = t, 0
                        path[g] = ch
                        res = b"".join(path[: g + 1])
                        return True
                    lc[ln] = nv

                n12 = bp if t == 12 else p12
                n15 = bp if t == 15 else p15
                if nh == rem and lm12[n12] > lc[2] and lm15[n15] > lc[6]:
                    if ln >= 0:
                        lc[ln] = ov
                    b[np], b[bp] = t, 0
                    continue
                if ctt:
                    k = tuple(b)
                    if tget(k, -1) >= rem:
                        if ln >= 0:
                            lc[ln] = ov
                        b[np], b[bp] = t, 0
                        continue
                    tt[k] = rem

                path[g] = ch
                if dfs(g + 1, rem - 1, nh, np, nmb, n12, n15):
                    return True
                if ln >= 0:
                    lc[ln] = ov
                b[np], b[bp] = t, 0
            return False

        if dfs(0, bound - 1, h0, bp0, mb0, p12_0, p15_0):
            return res
        bound += 2


def main():
    gc.disable()
    env = posix.environ
    in_dir = env.get(b"MAKEFUN_INPUT_DIR", b"/input")
    out_dir = env.get(b"MAKEFUN_OUTPUT_DIR", b"/output")
    files = [f for f in posix.listdir(in_dir) if f.endswith(b".in")]
    files.sort()
    tget = TOK_INT.__getitem__

    for fn in files:
        fd = posix.open(in_dir + b"/" + fn, posix.O_RDONLY)
        chunks = []
        while True:
            chunk = posix.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        posix.close(fd)
        raw = b"".join(chunks)

        cache = FAST_ANSWERS.copy()
        out = []
        for line in raw.splitlines():
            s = line.strip()
            if not s:
                continue
            ans = cache.get(s)
            if ans is None:
                ans = solve_board(tuple(map(tget, s.split())))
                cache[s] = ans
            out.append(ans)

        data = b"\n".join(out) + b"\n"
        ofd = posix.open(
            out_dir + b"/" + fn[:-3] + b".out",
            posix.O_WRONLY | posix.O_CREAT | posix.O_TRUNC,
            0o644,
        )
        w = posix.write(ofd, data)
        if w < len(data):
            mv = memoryview(data)
            n = len(data)
            while w < n:
                w += posix.write(ofd, mv[w:])
        posix.close(ofd)


if __name__ == "__main__":
    main()
    posix._exit(0)
