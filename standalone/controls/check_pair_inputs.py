"""Measure two neutral taps planned from the start of a selected pair.
Trace times come from BeatClock, player animation data from beats67.json.
The open-floor roll test runs separately in TestRiftPairs.cs.
"""
from collections import defaultdict
from pathlib import Path
import sys, json, math

dodge = json.loads(Path(__file__).with_name('beats67.json').read_text())['dodge']
minimum = defaultdict(lambda: 10000)
regular60 = defaultdict(lambda: 10000)
count = 0
seen = set()
for line in sys.stdin:
    if not line.startswith('Trace '):
        print(line.rstrip())
        continue
    _, form, phase, move, rate, first, gap = line.split()
    fps = int(rate)
    first = int(first) / 1e6
    second = first + int(gap) / 1e6
    seen.add((form, phase, move, rate))
    if fps not in (30, 45, 60):
        continue
    for name, clips in dodge.items():
        begin = max(v[1] * v[2] for v in clips)
        recovery = max(v[1] for v in clips)
        for mode, reaction, frames in [('standard', .28, 1), ('stress', .32, 2)]:
            extra = frames / fps
            for latency in (.05, .085, .12):
                for points in (0, 50, 100):
                    evade = .2 + .003 * points
                    def bounds(t):
                        return (math.ceil(1000 * max(reaction, t - begin - evade - latency + .002)),
                                math.floor(1000 * (t - begin - latency - extra - .002)))
                    a, b = bounds(first)
                    c, d = bounds(second)
                    span = min(b - a, d - c, (d - a - math.ceil(1000 * (recovery + extra))) // 2)
                    key = (mode, name, points)
                    minimum[key] = min(minimum[key], span)
                    if fps == 60 and latency == .085 and mode == 'standard':
                        regular60[key] = min(regular60[key], span)
                    count += 1
assert len(seen) == 180 and len(dodge) == 7 and count == 11340, (len(seen), len(dodge), count)
for mode in ('standard', 'stress'):
    for name in sorted(dodge):
        row = [minimum[mode, name, p] for p in (0, 50, 100)]
        if mode == 'standard':
            typical = [regular60[mode, name, p] for p in (0, 50, 100)]
            print('60fps', name, *typical)
            assert min(typical[1:]) > 0, (name, typical)
        print(mode, name, *row)
        assert row[0] <= row[1] <= row[2], (mode, name, row)
print('Checked', count, 'paired neutral dodge cases. Margins in ms at 0, 50 and 100 Evade. A negative margin means no robust stationary double dodge in the worst case.')
