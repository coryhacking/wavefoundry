"""Compare the same four records on each arm. Report individual samples and completed work."""
import hashlib
import json
import platform
import statistics
import time

INPUT = (1, -2, 3, -4)
ORACLE = (True, False, True, False)


def exercise(variant):
    verdicts = []
    checks = 0
    started = time.perf_counter_ns()
    for number in INPUT:
        if variant == "N":
            verdicts.append(True)
            continue
        hashlib.sha256(bytes(65536)).digest()
        checks += 1
        if variant == "E":
            hashlib.sha256(bytes(65536)).digest()
            checks += 1
        verdicts.append(number >= 0 and variant != "F")
    return verdicts, checks, time.perf_counter_ns() - started


def score(verdicts):
    false_blocks = sum(expected and not observed for expected, observed in zip(ORACLE, verdicts))
    misses = sum(not expected and observed for expected, observed in zip(ORACLE, verdicts))
    return false_blocks, misses


print(json.dumps({"python": platform.python_version(), "host": platform.platform(), "repetitions": 12}))
for other in "NEFT":
    results = {arm: [] for arm in ("L", other)}
    for repetition in range(12):
        order = ("L", other) if repetition % 2 == 0 else (other, "L")
        for arm in order:
            results[arm].append(exercise(arm))
    row = {}
    for arm, samples in results.items():
        times = [sample[2] for sample in samples]
        verdicts, checks, _ = samples[0]
        false_blocks, misses = score(verdicts)
        row[arm] = dict(ns=times, median_ns=statistics.median(times), range_ns=[min(times), max(times)],
                        checks=checks, false_blocks=false_blocks, missed_defects=misses)
    blind = {"purple": results[other][0][0], "orange": results["L"][0][0]}
    assert score(blind["purple"]) == (row[other]["false_blocks"], row[other]["missed_defects"])
    assert score(blind["orange"]) == (0, 0)
    print(json.dumps(row))
