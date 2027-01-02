"""Read the live ledger before planning work. Never edits or claims anything."""
import argparse
import hashlib
import io
import re
from collections import Counter, defaultdict

import manage as board


def pattern(term):
    key = term.strip().casefold().replace("\\", "/")
    board.check(bool(key), "请输入有效的编号或关键词。")
    text = re.escape(key)
    if re.fullmatch(r"(?:ue|bow|tool)_[a-z0-9_]+", key):
        text = r"(?<![a-z0-9_])" + text + r"(?![a-z0-9_])"
    elif re.fullmatch(r"[a-z][a-z0-9]*[0-9]", key):
        text += r"(?![0-9])"
    elif re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", key):
        text = r"(?<![a-z0-9_-])" + text + r"(?![a-z0-9_-])"
    return re.compile(text)


def lookup(terms, limit):
    # An atomic replacement may happen during a long read. Fail closed on drift.
    payload = board.LIVE.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    book = board.read(io.BytesIO(payload))
    tasks = board.extract(book)[0]
    print(f"{board.LIVE}\n{board.stamp()}   SHA-256 {digest}")
    print("收束待办", len(tasks), dict(Counter(r[3] for r in tasks)))
    for r in tasks:
        if r[3] != "已完成":
            print(f"{r[3]}  {r[0]}  {r[1]}  {r[5] or '未认领'}")
    if terms:
        hits = defaultdict(dict)
        queries = [pattern(s) for s in terms]
        for (tab, address), (_, value) in book[1].items():
            if not value:
                continue
            key = (tab, int(address.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")))
            hits[key][address] = value
        n = 0
        for (tab, number), fields in hits.items():
            hit = next(((v, m.start()) for v in fields.values() for q in queries
                        if (m := q.search(v.casefold().replace("\\", "/")))), None)
            if hit is None:
                continue
            n += 1
            if limit and n > limit:
                continue
            prefix = " ｜ ".join(fields.get(f"{c}{number}", "")[:65] for c in "ABC")
            value, pos = hit
            sample = value[max(0, pos - 40):pos + 115].replace("\n", " ")
            print(f"{tab} · {number}  {prefix}  {sample}")
        print(f"命中 {n} 行" + (f"，只显示前 {limit} 行" if limit and n > limit else ""))
    board.check(board.sha(board.LIVE) == digest, "台账已更新，舍弃上述结果并重读。")
    print("只读。按编号回查回执、分支、共用输入及保留清单。未命中不能推断未完成。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="*", help="物品 ID、项目编号、功能名或来源路径，任意匹配")
    parser.add_argument("--limit", type=int, default=0, help="限制显示行数，默认列出全部命中")
    args = parser.parse_args()
    lookup(args.terms, args.limit)
