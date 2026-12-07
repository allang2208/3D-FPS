"""Summarize -HillsEntryTrace logs and export direct resource roots for the offline registry inventory."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


def read_events(log):
    trip = None
    categories = ("LogStaticMesh:", "LogSkinnedAsset:", "LogTexture:", "LogMaterial:")
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            _, marker, payload = line.partition("HILLS_ENTRY_AB {")
            if marker:
                event = json.loads("{" + payload.strip())
                if event["event"] == "trip_begin":
                    trip = (event["pid"], event["trip"])
                elif event["event"] == "trip_end":
                    trip = None
                yield event
            elif trip and "waiting" in line.lower() and any(cat in line for cat in categories):
                package = re.search(r"/(?:Game|Engine)/[\w/.-]+", line)
                if package:
                    yield {"pid": trip[0], "trip": trip[1], "event": "engine_asset_wait_notice",
                           "package": package.group().split(".", 1)[0],
                           "log_utc": line.split("]", 1)[0].lstrip("[")}


def summarize(events):
    states = defaultdict(list)
    milestones = []
    frames = []
    sync = {}
    groups = defaultdict(set)
    engine_waits = {}
    peaks = {}
    for e in events:
        name = e["event"]
        if name == "engine_asset_wait_notice":
            notice = engine_waits.setdefault(e["package"], {"count": 0, "first_utc": e["log_utc"]})
            notice["count"] += 1
            notice["last_utc"] = e["log_utc"]
        elif name == "condition":
            key = e["condition"] + "/" + e["player"]
            states[key].append([round(e["t_s"], 6), e["ready"]])
        elif name == "resource_paths":
            for item in e["items"]:
                if item["path"]:
                    groups[item["path"]].add(e["batch"])
        elif name == "sync_package":
            item = sync.setdefault(e["package"], {"requests": 0, "by_scope": {}})
            item["requests"] += e["requests"]
            item["by_scope"][e["scope"]] = {k: e[k] for k in ("requests", "first_s", "last_s")}
        elif name == "frame_window":
            frames.append({k: e[k] for k in ("metric", "window_s", "n", "median_ms", "p95_ms", "max_ms", "over50")})
        elif name == "texture_memory":
            for k in ("streaming_bytes", "nonstreaming_bytes", "texture_pool_bytes"):
                peaks[k] = max(peaks.get(k, 0), e[k])
        else:
            row = dict(e)
            for k in ("trip", "pid", "map"):
                row.pop(k, None)
            milestones.append(row)
    # Intervals share a clock, but can overlap (including chapel inside settlement assembly).
    pairs = [
        ("map_load_begin", "map_load_end"),
        ("departure_save_begin", "departure_save_complete"),
        ("GroundRequestBegin", "GroundRequestCallback"),
        ("StructuresRequestBegin", "StructuresRequestCallback"),
        ("CombinedRequestBegin", "CombinedRequestCallback"),
        ("GroundAssemblyBegin", "GroundAssemblyEnd"),
        ("SettlementAssemblyBegin", "SettlementAssemblyEnd"),
        ("ChapelAssemblyBegin", "ChapelAssemblyEnd"),
        ("VillageBindingBegin", "VillageBindingEnd"),
        ("world_begin", "input_released"),
        ("input_released", "effective_movement"),
    ]
    intervals = []
    for start, end in pairs:
        began = None
        for event in milestones:
            if event["event"] == start:
                began = event["t_s"]
            elif event["event"] == end and began is not None:
                intervals.append({"from": start, "to": end, "start_s": began,
                                  "end_s": event["t_s"], "duration_s": event["t_s"] - began})
                began = None
    waits = []
    for key, history in states.items():
        for index, (since, ready) in enumerate(history):
            if not ready:
                until = history[index + 1][0] if index + 1 < len(history) else None
                waits.append({"condition_and_player": key, "first_observed_false_s": since,
                              "observed_true_s": until, "observed_wait_s": until - since if until is not None else None})
    return {
        "milestones": milestones,
        "overlapping_intervals": intervals,
        "observed_waits": waits,
        "conditions": dict(states),
        "frames": frames,
        "texture_memory_sampled_peak": peaks,
        "sync_packages": sync,
        "engine_asset_wait_notices": engine_waits,
        "resources": {k: sorted(v) for k, v in sorted(groups.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("logs", nargs="+", type=Path)
    args = parser.parse_args()
    trips = defaultdict(list)
    for log in args.logs:
        for e in read_events(log):
            trips[(str(log.resolve()), e["pid"], e["trip"])].append(e)
    if not trips:
        parser.error("No HILLS_ENTRY_AB events in the supplied logs")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result = [
        dict(log=key[0], pid=key[1], trip=key[2], **summarize(events))
        for key, events in trips.items()
    ]
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
