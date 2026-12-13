"""Canonical IDA* for the 4 by 4 sliding puzzle. Moves describe the blank."""

import posix


ROWS = tuple(i >> 2 for i in range(-1, 15))
COLS = tuple(i & 3 for i in range(-1, 15))
PLACE = (125, 25, 5, 1)


def penalties():
    # Each base-five digit is zero for an outsider or the tile's rank
    # in this line. All but an increasing subsequence must leave and return.
    penalty = [0] * 1250

    def fill(code, unused, tails, cost):
        # A leading 1 in base five marks the depth, even for empty cells.
        if code >= 625:
            index = code - 625
            penalty[index] = cost
            # The home row of 12 and home column of 15 use the second
            # half. Rank 4 can leave as part of the required detours
            # if a longest increasing subsequence can omit it.
            penalty[index + 625] = cost - (4 not in unused and 4 not in tails)
            return
        fill(code * 5, unused, tails, cost)
        for x in unused:
            # tails[i] is the smallest last rank for length i + 1.
            i = 0
            while i < len(tails) and tails[i] < x:
                i += 1
            new = tails[:i] + (x,) + tails[i + 1:]
            fill(code * 5 + x, unused - {x}, new, cost + (3 if i < len(tails) else 0))

    fill(1, {1, 2, 3, 4}, (), 0)
    return penalty


def graph():
    # Build down and right edges and their inverses in D, L, R, U slots.
    moves = (b"D", b"L", b"R", b"U")
    steps = [[None] * 4 for _ in range(16)]
    for z, row in enumerate(steps):
        r, c = divmod(z, 4)
        for d, k, a, col, home, rank, line, parallel, last in (
            (0, z + 4, r, c, ROWS, COLS, 16, 20 + c, 12),
            (2, z + 1, c, r, COLS, ROWS, 20, 16 + r, 15),
        ):
            if a == 3:
                continue
            forward, reverse = [], []
            for t, h in enumerate(home):
                # The parallel line changes code but keeps its order.
                # Index 24 is a dummy for tiles outside both cross lines.
                side = (h + 1) * (PLACE[a] - PLACE[a + 1]) if rank[t] == col else 0
                if h == a:
                    index, delta = line + h, (rank[t] + 1) * PLACE[col]
                elif h == a + 1:
                    index, delta = line + h, -(rank[t] + 1) * PLACE[col]
                else:
                    index, delta = 24, 0
                away = 1 if h > a else 0
                # Crossing out of the last row (column) with tile 12 (15)
                # uses up a candidate for the final move.
                cost = 3 * away + (t == last and a == 2)
                forward.append((cost, index, delta, side, away))
                reverse.append((3 - cost, index, -delta, -side, 1 - away))
            row[d] = [k, forward, parallel, moves[d]]
            steps[k][3 - d] = [z, reverse, parallel, moves[3 - d]]
    steps = [tuple(filter(None, row)) for row in steps]
    for z, row in enumerate(steps):
        for edge in row:
            edge.append(tuple(e for e in steps[edge[0]] if e[0] != z))
    return steps


def tight(board, z, left, credit, edges):
    # With no detours left, every move must approach home. Preserve
    # at least one possible final move until the very last step.
    if left == 1:
        return b"D" if z == 11 else b"R"
    for k, change, parallel, move, children in edges:
        tile = board[k]
        remaining = credit - change[tile][0]
        if remaining > 0:
            board[z] = tile
            tail = tight(board, k, left - 1, remaining, children)
            if tail:
                return move + tail
            board[k] = tile


def search(board, z, left, credit, edges, penalty, spare):
    for k, change, parallel, move, children in edges:
        tile = board[k]
        cost, line, delta, side, away = change[tile]
        old = board[line]
        new = old + delta
        remaining = credit - cost + penalty[old] - penalty[new]
        if remaining <= 0:
            continue
        # A blank's contents are never read. Restore only the cell
        # that becomes occupied again when we backtrack.
        board[z] = tile
        if spare == away:
            tail = tight(board, k, left - 1, remaining, children)
        else:
            before = board[parallel]
            board[line] = new
            board[parallel] = before + side
            tail = search(board, k, left - 1, remaining, children, penalty, spare - away)
            board[parallel] = before
            board[line] = old
        if tail:
            return move + tail
        board[k] = tile


TABLES = None


def solve_board(tiles):
    global TABLES
    board = [*tiles, 0, 0, 625, 0, 0, 0, 625, 0, 0]
    z = board.index(0)
    md = 0
    for i, tile in enumerate(tiles):
        if tile:
            r, c = divmod(i, 4)
            md += abs(r - ROWS[tile]) + abs(c - COLS[tile])
            if ROWS[tile] == r:
                board[16 + r] += (COLS[tile] + 1) * PLACE[c]
            if COLS[tile] == c:
                board[20 + c] += (ROWS[tile] + 1) * PLACE[r]
    if md <= 1:
        return b"" if not md else b"D" if z == 11 else b"R"
    if TABLES is None:
        TABLES = penalties(), graph()
    penalty, steps = TABLES
    # A path of length md + 2*spare must have exactly spare moves away.
    # Credit = 3*(spare - required departures) + eligible endings.
    # There are at most two endings, so positive credit is necessary.
    endings = (board.index(12) >= 12) + (board.index(15) & 3 == 3)
    cost = sum(penalty[x] for x in board[16:]) - endings
    spare = cost // 3 + 1
    while True:
        if spare:
            path = search(board, z, md + 2 * spare, 3 * spare - cost, steps[z], penalty, spare)
        else:
            path = tight(board, z, md, -cost, steps[z])
        if path:
            return path
        spare += 1


def main():
    env = posix.environ
    source = env.get(b"MAKEFUN_INPUT_DIR", b"/input") + b"/"
    target = env.get(b"MAKEFUN_OUTPUT_DIR", b"/output") + b"/"
    name, = posix.listdir(source)
    with open(source + name, "rb") as inp:
        lines = inp.read().splitlines()
    results = {}
    for line in lines:
        if line not in results:
            results[line] = solve_board(tuple(map(int, line.split())))
    with open(target + name[:-3] + b".out", "wb") as out:
        out.write(b"\n".join(map(results.__getitem__, lines)) + b"\n")


if __name__ == "__main__":
    main()
    posix._exit(0)
