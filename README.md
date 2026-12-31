# urltest-flap-simulator

Replay a history of proxy health-check samples and see what a
Clash/Mihomo-style `url-test` or `fallback` group would have picked —
and how often it would have flapped between nodes.

Zero dependencies, Python 3 standard library only.

## Usage

```bash
# synthetic demo data
python3 urltest_flap.py --demo
python3 urltest_flap.py --demo --strategy fallback

# your own history (CSV: ts,node,latency_ms,ok  — or a JSON list)
python3 urltest_flap.py samples.csv --tolerance 80
```

Example output:

```
strategy=url-test tolerance=50ms ticks=60 switches=3 flap_rate=5.1%
  hk-1       up=59/60 median=82ms p90=118ms picked=41
  jp-1       up=55/60 median=97ms p90=121ms picked=19
  ...
  tolerance   0ms -> 11 switches
  tolerance  50ms -> 3 switches
  tolerance 200ms -> 1 switches
```

The tolerance sweep at the end is the point: if a small `tolerance`
in your group config makes the selected node bounce every check
interval, raising it (or switching to `fallback`) usually steadies
long-lived connections without giving up much latency.

## Sample format

CSV with header `ts,node,latency_ms,ok`, one row per check, or JSON:
`[{"ts": 0, "node": "hk-1", "latency_ms": 82, "ok": true}]`.
`ok` accepts `1/0`, `true/false`, `yes/no`.
