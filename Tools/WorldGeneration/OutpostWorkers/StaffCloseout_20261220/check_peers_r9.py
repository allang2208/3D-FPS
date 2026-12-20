"""Validate both sides of one explicit run_peer_check.ps1 loopback run."""
import itertools
import json
import re
import sys
from pathlib import Path


def read(batch, side):
    log = (batch / (side + ".log")).read_text(encoding="utf-8", errors="replace")
    events = [dict(re.findall(r"(\w+)=([^\s]+)", line)) for line in log.splitlines()
              if "OBS_WIRE mode=" in line]
    if not events or "OBS_WIRE end stage=4" not in log:
        raise ValueError(f"{side} did not finish all stages")
    if "OBS_WIRE concurrent held=1 released=1" not in log and side == "Server":
        raise ValueError("Conversation did not pause / resume")
    if side == "Server" and not re.search(r"OBS_WIRE visitor host=[01] failures=0\b", log):
        raise ValueError("Visitor check failed")
    if any(row["roles"] != "0,1" for row in events):
        raise ValueError("Unexpected assistant roles")
    groups = [(state, list(rows)) for state, rows in itertools.groupby(events, lambda r: r["state"])]
    if [s for s, _ in groups] != ["11,11,11", "5,2,1", "0,2,1", "11,11,11", "3,1,2"]:
        raise ValueError(f"{side} incorrect sequence {[s for s, _ in groups]}")
    sleep, walk, talking, again, awake = [rows for _, rows in groups]
    dedicated = events[0]["mode"] == "1"
    if dedicated:
        if any(r["ticks"] != "0,0,0" or r["heads"] != "0,0" or r["assets"] != "0,0,0" or
               r["books"] != "0,0" for r in events):
            raise ValueError("Visual resources active on dedicated server")
    else:
        for row in [sleep[-1], again[-1]]:
            if row["ticks"] != "0,0,0" or row["heads"] != "0,0" or row["books"] != "0,0":
                raise ValueError(f"{side} still animating in sleep")
        if not 55 <= float(sleep[-1]["hip"]) <= 63 or float(again[-1]["hip"]) < 90:
            raise ValueError(f"{side} sleep pose was not restored")
        for group in [walk, talking, awake]:
            row = group[-1]
            if row["ticks"] != "1,1,1" or row["heads"] != "1,1" or row["assets"] != "1,1,1":
                raise ValueError(f"{side} wake did not restore tick and assets")
        if side == "Client":
            if "OBS_WIRE books far=off near=restored" not in log:
                raise ValueError("Book tracking did not stop at range and resume up close")
            if not all(any(row["books"].split(",")[i] == "1" for row in walk + talking) for i in (0, 1)):
                raise ValueError("Book failed to appear on client")
            if awake[-1]["books"] != "0,0":
                raise ValueError("Book did not hide when changing roles")
    x = [float(row["x"]) for row in events]
    if not 225 <= x[-1] - x[0] <= 241 or any(b < a - 0.01 for a,b in zip(x,x[1:])):
        raise ValueError(f"{side} movement discontinuity")
    if len(set(r["x"] for r in talking + again + awake)) > 1:
        raise ValueError("Drift during pause")
    return dict(mode=int(events[0]["mode"]), samples=len(events), states=[k for k,_ in groups],
                final_x=x[-1], displacement=round(x[-1]-x[0], 2), seated_hip=float(sleep[-1]["hip"]),
                resting_hip=float(again[-1]["hip"]), books=sorted({r["books"] for r in events}),
                epoch=[group[-1]["epoch"] for group in (walk,talking,awake)])


if __name__ == "__main__":
    path = Path(sys.argv[1])
    server, client = (read(path, name) for name in ("Server", "Client"))
    if server["mode"] not in (1, 2) or client["mode"] != 3:
        raise ValueError("Unexpected world modes")
    if abs(server["final_x"]-client["final_x"]) > .02:
        raise ValueError("Final location disagrees")
    if server["mode"] == 2 and server["epoch"] != client["epoch"]:
        raise ValueError("Animation clocks disagree")
    report = json.dumps(dict(server=server, client=client), indent=2)
    (path / "result.json").write_text(report, encoding="utf-8")
    print("OBS_WIRE OK", path, client)
