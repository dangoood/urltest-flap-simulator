#!/usr/bin/env python3
"""Simulate url-test / fallback proxy-group selection and count flapping.

Feed it a history of health-check samples (CSV or JSON) and it replays
what a Clash/Mihomo-style group would have picked at each tick, how
often it switched (flapped), and whether a larger tolerance would have
kept things steadier. Zero dependencies, standard library only.

CSV columns:  ts,node,latency_ms,ok
JSON:         [{"ts": 0, "node": "hk-1", "latency_ms": 82, "ok": true}, ...]
"""
import argparse
import csv
import json
import random
import statistics
import sys
from collections import defaultdict


def load_samples(path):
    with open(path, encoding="utf-8") as fh:
        if path.endswith(".json"):
            rows = json.load(fh)
        else:
            rows = list(csv.DictReader(fh))
    samples = []
    for row in rows:
        ok = str(row.get("ok", "1")).lower() in ("1", "true", "yes", "ok")
        try:
            latency = float(row["latency_ms"]) if ok else None
        except (KeyError, TypeError, ValueError):
            latency, ok = None, False
        samples.append({
            "ts": float(row.get("ts", len(samples))),
            "node": str(row["node"]),
            "latency": latency,
            "ok": ok,
        })
    return sorted(samples, key=lambda s: s["ts"])


def demo_samples(seed=7, ticks=60):
    rng = random.Random(seed)
    bases = {"hk-1": 78, "jp-1": 96, "sg-1": 112, "us-1": 168}
    out = []
    for tick in range(ticks):
        for node, base in bases.items():
            drift = 26 * ((tick // 9) % 3 - 1) if node == "hk-1" else 0
            latency = max(18.0, rng.gauss(base + drift, 14))
            ok = rng.random() > (0.08 if node == "jp-1" else 0.02)
            out.append({"ts": float(tick), "node": node,
                        "latency": round(latency, 1) if ok else None, "ok": ok})
    return out


def group_by_tick(samples):
    ticks = defaultdict(dict)
    order = []
    for s in samples:
        if s["node"] not in order:
            order.append(s["node"])
        ticks[s["ts"]][s["node"]] = s
    return [ticks[ts] for ts in sorted(ticks)], order


def simulate(samples, strategy="url-test", tolerance=50.0):
    ticks, order = group_by_tick(samples)
    current, picks, switches = None, [], 0
    for tick in ticks:
        alive = {n: s["latency"] for n, s in tick.items() if s["ok"]}
        if not alive:
            picks.append(None)
            continue
        if strategy == "fallback":
            choice = next(n for n in order if n in alive)
        else:  # url-test: fastest wins, unless current is within tolerance
            fastest = min(alive, key=alive.get)
            if current in alive and alive[current] - alive[fastest] <= tolerance:
                choice = current
            else:
                choice = fastest
        if current is not None and choice != current:
            switches += 1
        current = choice
        picks.append(choice)
    return picks, switches, order


def report(samples, strategy, tolerance):
    picks, switches, order = simulate(samples, strategy, tolerance)
    per_node = defaultdict(list)
    for s in samples:
        if s["ok"]:
            per_node[s["node"]].append(s["latency"])
    total = len([s for s in samples])
    print(f"strategy={strategy} tolerance={tolerance:g}ms ticks={len(picks)} "
          f"switches={switches} flap_rate={switches / max(1, len(picks) - 1):.1%}")
    for node in order:
        vals = per_node.get(node, [])
        seen = len([s for s in samples if s["node"] == node])
        picked = picks.count(node)
        if vals:
            print(f"  {node:<10} up={len(vals)}/{seen} "
                  f"median={statistics.median(vals):.0f}ms "
                  f"p90={sorted(vals)[int(len(vals) * 0.9) - 1]:.0f}ms picked={picked}")
        else:
            print(f"  {node:<10} up=0/{seen} picked=0")
    if strategy == "url-test":
        for tol in (0, 25, 50, 100, 200):
            _, sw, _ = simulate(samples, strategy, tol)
            print(f"  tolerance {tol:>3}ms -> {sw} switches")
    _ = total
    return switches


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", help="CSV or JSON sample history")
    ap.add_argument("--demo", action="store_true", help="use synthetic samples")
    ap.add_argument("--strategy", choices=("url-test", "fallback"), default="url-test")
    ap.add_argument("--tolerance", type=float, default=50.0,
                    help="ms of slack before url-test abandons the current node")
    args = ap.parse_args(argv)
    if args.demo:
        samples = demo_samples()
    elif args.file:
        samples = load_samples(args.file)
    else:
        ap.error("give a sample file or --demo")
    if not samples:
        print("no samples", file=sys.stderr)
        return 1
    report(samples, args.strategy, args.tolerance)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
