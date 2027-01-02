#!/usr/bin/env python3
"""Warn about dependency chains that force one-card waves (`super-board lint`).

The planner starts a card only once every issue blocking it has closed, so tickets
that each block the next run one card per wave. A card's blockers are what
super-board-deps.sh reads: its newest `blocked-by:` comment line, else its
`## Blocked by` section. Reads the graph that script prints and reports, in landing
order, every chain longer than `lint.max_chain_depth` cards (default 3): for each
blocker link, the longest chain through it, so two deep chains that meet at one card
are both listed. Also prints
the longest chain, the cards that could start now (no open blocker; with `--items`,
which is super-board-card.sh items, only Ready and Blocked cards, the ones the planner
starts or sweeps back to Ready), and cards stuck in or behind a blocker cycle.

A warning only: exit 0 whatever it finds; exit 64 on malformed input.
"""
import argparse
import json
import sys

DEFAULT_DEPTH = 3
STARTABLE = {"Ready", "Blocked"}  # the planner starts Ready cards and sweeps free Blocked ones


class InputError(Exception):
    pass


def load(path, what):
    try:
        with open(path, encoding="utf-8") as source:
            return json.load(source)
    except (OSError, ValueError) as exc:
        raise InputError(f"cannot read {what} {path}: {exc}") from exc


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def depth_limit(config):
    lint = config.get("lint", {}) if isinstance(config, dict) else None
    if not isinstance(lint, dict):
        raise InputError("config must be a JSON object and its lint key an object")
    value = lint.get("max_chain_depth", DEFAULT_DEPTH)
    if not is_int(value) or value < 1:
        raise InputError(f"lint.max_chain_depth must be a whole number of cards, 1 or more; got {value!r}")
    return value


def parse_graph(deps):
    """{number: (open blockers, runnable)} from a super-board-deps.sh graph."""
    if not isinstance(deps, dict) or not all(isinstance(e, dict) for e in deps.values()):
        raise InputError("deps graph must be a JSON object of objects keyed by issue number")
    graph = {}
    for key, entry in deps.items():
        number, blockers, runnable = entry.get("number"), entry.get("openBlockers"), entry.get("runnable")
        if not (is_int(number) and isinstance(blockers, list) and all(is_int(b) for b in blockers)
                and isinstance(runnable, bool)):
            raise InputError(f"deps entry {key!r} needs an integer number, integer openBlockers and a runnable")
        graph[number] = (blockers, runnable)
    return graph


def parse_statuses(items):
    if not isinstance(items, dict) or not isinstance(items.get("items"), list):
        raise InputError('items must be the super-board-card.sh items shape: {"items": [...]}')
    rows = [r for r in items["items"] if isinstance(r, dict) and isinstance(r.get("content"), dict)]
    return {r["content"]["number"]: r.get("status") for r in rows if is_int(r["content"].get("number"))}


def longest_of(chains):
    """The longest chain; a tie goes to the one with the lower issue numbers."""
    return max(chains, key=lambda c: (len(c), [-n for n in c]), default=[])


def report(graph, limit, statuses):
    # Topological walk from the cards with no open blocker: no recursion, and a
    # cycle simply never empties, so its cards (and those behind it) stay unvisited.
    waiting = {n: sorted({b for b in blockers if b in graph}) for n, (blockers, _) in graph.items()}
    unblocks = {n: [] for n in graph}
    for n, blockers in waiting.items():
        for b in blockers:
            unblocks[b].append(n)
    left = {n: len(b) for n, b in waiting.items()}
    ready = sorted((n for n, count in left.items() if count == 0), reverse=True)
    best = {}  # card -> longest chain ending at it, in landing order (keys in walk order)
    while ready:
        card = ready.pop()
        best[card] = [*longest_of(best[b] for b in waiting[card]), card]
        for waiter in unblocks[card]:
            left[waiter] -= 1
            if left[waiter] == 0:
                ready.append(waiter)
    ahead = {}  # card -> longest chain starting at it
    for card in reversed(list(best)):
        ahead[card] = [card, *longest_of(ahead[w] for w in unblocks[card] if w in best)]
    # The longest chain through each blocker link, longest first. A link already
    # on a listed chain lies on one as long as its own, so it needs no second chain.
    links = sorted((-len(best[b]) - len(ahead[c]), b, c) for c in best for b in waiting[c])
    deep, covered = [], set()
    for size, b, c in links:
        if -size <= limit:
            break
        if (b, c) not in covered:
            deep.append(best[b] + ahead[c])
            covered.update(zip(deep[-1], deep[-1][1:]))
    return {
        "limit": limit,
        "deepChains": sorted(deep, key=lambda c: (-len(c), c)),
        "longest": longest_of(best.values()),
        "startNow": sorted(n for n, (_, runnable) in graph.items()
                           if runnable and (statuses is None or statuses.get(n) in STARTABLE)),
        "stuck": sorted(n for n in graph if n not in best),
    }


def cards(count):
    return f"{count} card{'' if count == 1 else 's'}"


def numbers(chain, sep=" → "):
    return sep.join(f"#{n}" for n in chain)


def text(result):
    limit, deep, stuck, start = result["limit"], result["deepChains"], result["stuck"], result["startNow"]
    lines = ["🔗 Dependency chains (a warning; nothing is held)"]
    if deep:
        lines.append(f"⚠️ {len(deep)} chain{'' if len(deep) == 1 else 's'} longer than {cards(limit)} "
                     "(each card waits for the one before it, one wave each):")
        lines += [f"   - {numbers(c)} ({cards(len(c))})" for c in deep]
    else:
        lines.append(f"✅ No chain longer than {cards(limit)}.")
    if stuck:
        lines.append(f"⚠️ In or behind a blocker cycle, never startable: {numbers(stuck, ', ')}")
    longest = result["longest"]
    lines.append(f"📏 Longest chain: {numbers(longest)} ({cards(len(longest))})" if longest
                 else "📏 Longest chain: none (no open cards)")
    lines.append(f"🚀 Could start now: {cards(len(start))}" + (f" ({numbers(start, ', ')})" if start else ""))
    if deep or stuck:
        lines.append("💡 Split or reorder so more cards start at once: drop a blocker that is not a real "
                     "dependency, or split a card into slices that need only part of its blocker. A card's "
                     "newest `blocked-by:` comment line wins over its `## Blocked by` section: change both, "
                     "or post a new `blocked-by:` line.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="super-board config (reads lint.max_chain_depth)")
    parser.add_argument("--deps", required=True, help="super-board-deps.sh output")
    parser.add_argument("--items", help="super-board-card.sh items output; start-now then counts only Ready and Blocked cards")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args()
    try:
        limit = depth_limit(load(args.config, "config"))
        graph = parse_graph(load(args.deps, "deps graph"))
        statuses = parse_statuses(load(args.items, "items")) if args.items else None
    except InputError as exc:
        print(f"super-board-chains: {exc}", file=sys.stderr)
        return 64
    result = report(graph, limit, statuses)
    # The report holds emoji; a piped stdout on Windows defaults to cp1252 and would exit 1.
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print(json.dumps(result) if args.json else text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
