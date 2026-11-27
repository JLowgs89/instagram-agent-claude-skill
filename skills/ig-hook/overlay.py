#!/usr/bin/env python3
"""
overlay.py - score on-screen text for a visual that carries no voice (a stock
clip under a Reel, a photo under a carousel cover), time it against the
visual, and write the card spec a video or slide builder can read.

What this is:  local heuristics on the text alone. The hook card is scored
with hookscore.py's checks (specificity, stakes, front-loading, address) from
../ig-reel, so a spoken hook and an on-screen hook are judged the same way.
On top of that it checks what only matters on screen: words per card, whether
each card stays up long enough to read, whether the cards fit the clip, and
on a short Reel whether the last card leads back into the first.

What this is NOT:  a view predictor. Read time is an ASSUMPTION (about 3 words
a second plus half a second per card, set with --wps and --pad). Tune it from
your retention graph, not from this script.

Input: one card per line. Several options go in one file, separated by a line
of three dashes. Blank lines are ignored.

Usage
  python3 overlay.py cards.txt --seconds 5 --kind reel --space top
  python3 overlay.py cards.txt --seconds 5 --subject "toddler pulling books off a shelf"
  python3 overlay.py cards.txt --kind cover --json spec.json        # winner's spec
  python3 overlay.py cards.txt --seconds 12 --pick 2 --json spec.json
"""

import argparse
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ig-reel"))
import hookscore  # noqa: E402  (the same checks /ig-reel scores spoken hooks with)

SHORT_REEL = 7.0        # seconds: one card, or a hook and a payoff
HOOK_WORDS = 6          # the hook card, read at arm's length
CARD_WORDS = 8          # any later card on a Reel
COVER_WORDS = 10        # a carousel cover is read standing still
SPACES = ("top", "middle", "bottom")
STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "for", "with",
        "is", "it", "its", "it's", "they", "their", "them", "this", "that", "my", "your",
        "you", "i", "me", "we", "be", "are", "was", "one", "just", "so", "up", "from"}


def clamp(n):
    return max(0.0, min(100.0, n))


def words(text):
    return hookscore.words(text)


def content_words(text):
    out = set()
    for w in words(text):
        w = w.lower().strip("'’.,!?\"")
        if len(w) > 2 and w not in STOP:
            out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def read_time(card, wps, pad):
    return pad + len(words(card)) / wps


def plan_timing(cards, seconds, wps, pad):
    """Each card's share of the clip, in proportion to what it takes to read."""
    need = [read_time(c, wps, pad) for c in cards]
    total = sum(need)
    if not seconds:
        seconds = total
    scale = seconds / total if total else 1
    t, out = 0.0, []
    for c, n in zip(cards, need):
        end = t + n * scale
        out.append({"text": c, "start": round(t, 2), "end": round(end, 2)})
        t = end
    out[-1]["end"] = round(seconds, 2)
    return out, total, seconds


def check_card_length(cards, kind):
    limit_first = COVER_WORDS if kind == "cover" else HOOK_WORDS
    over = []
    for i, c in enumerate(cards):
        lim = limit_first if i == 0 else (COVER_WORDS if kind != "reel" else CARD_WORDS)
        n = len(words(c))
        if n > lim:
            over.append((i + 1, n, lim))
    if not over:
        return 100.0, f"{len(cards)} card(s), hook {len(words(cards[0]))} words"
    worst = max(n - lim for _, n, lim in over)
    return clamp(100 - worst * 15 - (len(over) - 1) * 10), "; ".join(
        f"card {i} has {n} words (want {lim} or fewer)" for i, n, lim in over)


def check_read_time(cards, seconds, kind, wps, pad):
    if kind != "reel" or not seconds:
        return 100.0, "read at the viewer's pace"
    need = sum(read_time(c, wps, pad) for c in cards)
    if need <= seconds:
        return 100.0, f"needs ~{need:.1f}s of {seconds:.1f}s"
    short = need - seconds
    return clamp(100 - short * 30), f"needs ~{need:.1f}s to read, the clip is {seconds:.1f}s: cut words or cards"


def check_shape(cards, seconds, kind):
    if kind == "reel" and seconds and seconds <= SHORT_REEL and len(cards) > 2:
        return 30.0, f"{len(cards)} cards on a {seconds:.0f}s Reel: one card, or a hook and a payoff"
    if kind == "cover" and len(cards) > 1:
        return 40.0, "a cover is one card; the rest belongs on the slides"
    return 100.0, f"{len(cards)} card(s) for a {kind}"


def check_loop(cards, seconds, kind):
    """A short Reel replays. The last card should lead back into the first."""
    if kind != "reel" or not seconds or seconds > SHORT_REEL:
        return None
    last, first = cards[-1].strip(), cards[0]
    if len(cards) == 1 and last.endswith(("...", "…")):
        return 100.0, "unfinished line: the replay is the payoff"
    shared = content_words(last) & content_words(first)
    if len(cards) > 1 and shared:
        return 100.0, f"loop word: {', '.join(sorted(shared)[:2])}"
    if last.endswith(("...", "…", "?")):
        return 90.0, "ends open, so the replay reads on"
    return 60.0, "no loop: echo a word from the hook in the last card, or end it open"


def check_not_caption(cards, subject):
    """Text that says what the picture already shows is a wasted card."""
    if not subject:
        return None
    seen = content_words(subject)
    hook = content_words(cards[0])
    if not hook:
        return 50.0, "the hook has no content words"
    share = len(hook & seen) / len(hook)
    if share >= 0.6:
        return 35.0, f"the hook describes the picture ({', '.join(sorted(hook & seen)[:3])}): say what it cannot"
    return 100.0, "adds something the picture does not show"


def hook_check(card):
    """hookscore's checks except LENGTH (that one is for spoken lines), as ONE score,
    weighted to its weakest part the way hookscore weights a whole hook."""
    results, _, _, flags = hookscore.run(card)
    parts = {k: results[k] for k in ("SPECIFICITY", "STAKES", "FRONTLOAD", "ADDRESS")}
    if re.match(r"(?i)\s*pov\b", card):   # "POV:" puts the viewer in the shot
        parts["ADDRESS"] = (100.0, "POV puts the viewer in it")
    vals = [v[0] for v in parts.values()]
    weakest = min(parts, key=lambda k: parts[k][0])
    s = clamp(statistics.mean(vals) * 0.6 + min(vals) * 0.4)
    detail = ", ".join(f"{k.lower()} {v[0]:.0f}" for k, v in parts.items()) + f"; weakest: {parts[weakest][1]}"
    return (s, detail), flags


def score(cards, args):
    hook, flags = hook_check(cards[0])
    checks = {
        "CARDS": check_card_length(cards, args.kind),
        "SHAPE": check_shape(cards, args.seconds, args.kind),
        "READ TIME": check_read_time(cards, args.seconds, args.kind, args.wps, args.pad),
    }
    for name, r in (("LOOP", check_loop(cards, args.seconds, args.kind)),
                    ("NOT A CAPTION", check_not_caption(cards, args.subject))):
        if r:
            checks[name] = r
    checks["HOOK"] = hook
    scores = [v[0] for v in checks.values()]
    overall = clamp(statistics.mean(scores) * 0.6 + min(scores) * 0.4 - len(flags) * 15)
    verdict = "STRONG" if overall >= 70 and min(scores) >= 55 and not flags else ("OK" if overall >= 50 else "WEAK")
    return checks, overall, verdict, flags


def read_options(path):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    options, cur = [], []
    for line in text.splitlines():
        if line.strip() == "---":
            if cur:
                options.append(cur)
            cur = []
        elif line.strip():
            cur.append(line.strip())
    if cur:
        options.append(cur)
    return options


def main():
    p = argparse.ArgumentParser(description="Score and time on-screen text for a clip or a photo.")
    p.add_argument("file", help="cards, one per line; options separated by ---; - for stdin")
    p.add_argument("--seconds", type=float, default=0, help="length of the clip (a Reel)")
    p.add_argument("--kind", choices=("reel", "cover", "slides"), default="reel")
    p.add_argument("--space", choices=SPACES, default="top", help="where the picture has room for text")
    p.add_argument("--subject", default="", help="what the picture shows, in plain words")
    p.add_argument("--wps", type=float, default=3.0, help="assumed reading speed, words per second")
    p.add_argument("--pad", type=float, default=0.5, help="assumed seconds per card to notice it")
    p.add_argument("--pick", type=int, default=0, help="write this option's spec instead of the winner's")
    p.add_argument("--json", help="write the spec here")
    args = p.parse_args()

    options = read_options(args.file)
    if not options:
        sys.exit("no cards found")
    rows = []
    for i, cards in enumerate(options, 1):
        checks, overall, verdict, flags = score(cards, args)
        rows.append((overall, i, cards, checks, verdict, flags))
    for overall, i, cards, checks, verdict, flags in sorted(rows, key=lambda r: -r[0]):
        print(f"\n#{i}  {overall:5.1f}  {verdict}")
        for c in cards:
            print(f"     | {c}")
        for name, (s, detail) in checks.items():
            print(f"     {name:<18} {s:5.1f}  {detail}")
        for f in flags:
            print(f"     ! {f}")
    print(f"\nRead time is an assumption: {args.wps:g} words a second plus {args.pad:g}s a card. Tune it from retention.")

    chosen = next(r for r in rows if r[1] == args.pick) if args.pick else max(rows, key=lambda r: r[0])
    if args.json:
        timed, need, total = plan_timing(chosen[2], args.seconds if args.kind == "reel" else 0, args.wps, args.pad)
        spec = {"kind": args.kind, "seconds": round(total, 2), "position": args.space, "cards": timed,
                "score": round(chosen[0], 1), "verdict": chosen[4],
                "readTime": {"wps": args.wps, "pad": args.pad, "needs": round(need, 2), "assumed": True}}
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=1, ensure_ascii=False)
        print(f"spec for option #{chosen[1]} written to {args.json}")


if __name__ == "__main__":
    main()
