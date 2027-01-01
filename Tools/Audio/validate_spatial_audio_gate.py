"""Static code gate enforcing 3D spatialization & distance attenuation on all world-space audio calls.

Checks every .cpp / .h / .inl under FPSGAME/Source/FPSGAME for raw
UGameplayStatics::{PlaySoundAtLocation, SpawnSoundAtLocation, SpawnSoundAttached}
calls that omit an explicit USoundAttenuation* (or pass nullptr) and fail to configure
component-level AttenuationSettings / AttenuationOverrides / AdjustAttenuation.

Usage:
  python -X utf8 FPSGAME/Tools/Audio/validate_spatial_audio_gate.py
Exit code: 0 on 0 violations, 1 on any violation.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "Source" / "FPSGAME"
EXEMPT_FILES = {"Audio/ColdSteelSpatialAudio.cpp"}


def split_args(s: str):
    args = []
    depth = 0
    in_str = False
    esc = False
    cur = []
    for ch in s:
        if in_str:
            cur.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            cur.append(ch)
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    if cur:
        args.append("".join(cur).strip())
    return args


def strip_comments(src: str) -> str:
    # Preserve newlines so line numbers stay exact
    def repl(m):
        return "\n" * m.group(0).count("\n")
    src = re.sub(r"/\*.*?\*/", repl, src, flags=re.DOTALL)
    src = re.sub(r"//[^\n]*", "", src)
    return src


def main() -> int:
    total_raw_3d = 0
    total_unified = 0
    violations = []

    raw_pat = re.compile(r"\b(PlaySoundAtLocation|SpawnSoundAtLocation|SpawnSoundAttached)\s*\(")
    unified_pat = re.compile(r"ColdSteelSpatialAudio::(PlayAtLocation|SpawnAtLocation|SpawnAttached)\s*\(")

    for p in sorted(ROOT.rglob("*")):
        if p.suffix not in (".cpp", ".h", ".inl"):
            continue
        rel = p.relative_to(ROOT).as_posix()
        txt = strip_comments(p.read_text(encoding="utf-8", errors="ignore"))
        total_unified += len(unified_pat.findall(txt))
        if rel in EXEMPT_FILES:
            continue

        for m in raw_pat.finditer(txt):
            fn = m.group(1)
            i = m.end()
            depth = 1
            in_str = False
            esc = False
            while i < len(txt) and depth > 0:
                ch = txt[i]
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                else:
                    if ch == '"':
                        in_str = True
                    elif ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                i += 1
            if depth != 0:
                continue
            total_raw_3d += 1
            arg_str = txt[m.end() : i - 1]
            args = split_args(arg_str)

            has_atten = False
            if fn in ("PlaySoundAtLocation", "SpawnSoundAtLocation"):
                for idx in (6, 7):
                    if idx < len(args) and args[idx] not in ("nullptr", "NULL", "0", "") and not re.match(r"^[0-9.\-+fF]+$", args[idx]):
                        has_atten = True
            elif fn == "SpawnSoundAttached":
                for idx in (9, 10):
                    if idx < len(args) and args[idx] not in ("nullptr", "NULL", "0", "") and not re.match(r"^[0-9.\-+fF]+$", args[idx]):
                        has_atten = True

            ctx = txt[i : i + 500]
            if fn.startswith("SpawnSound") and any(
                k in ctx for k in ("AttenuationSettings", "AttenuationOverrides", "AdjustAttenuation", "ApplyToComponent")
            ):
                has_atten = True

            if not has_atten:
                ln = txt[: m.start()].count("\n") + 1
                violations.append((rel, ln, fn, " ".join(arg_str.split())[:100]))

    print(
        f"SPATIAL_AUDIO_GATE: unified_calls={total_unified} raw_3d_with_atten={total_raw_3d - len(violations)} "
        f"violations={len(violations)}"
    )
    for rel, ln, fn, snippet in violations:
        print(f"  VIOLATION {rel}:{ln} {fn}({snippet})")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
