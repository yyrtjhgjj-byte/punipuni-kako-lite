#!/usr/bin/env python3
"""Build a lightweight mirror of a public archive board.

Fetches subject.txt from the origin board, keeps only the latest N
threads (the head of subject.txt, which is ordered by most recently
archived), mirrors the corresponding dat files, and removes dat files
that fell out of the trimmed list. All bytes are preserved as-is
(Shift_JIS); nothing is transcoded.
"""
import argparse
import html
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

ORIGIN = "https://bbs.punipuni.eu/kakovaporeon"
# The archive board stopped receiving new Genshin threads on 2026-12-23
# (stuck at Part21951 while the live board reached Part22003), so merge
# the live board's subject.txt in as well; it holds the newest threads.
LIVE = "https://bbs.punipuni.eu/vaporeon"
KEEP = 100
KEYWORD = "原神".encode("shift_jis")
UA = "punipuni-kako-lite/1.0 (+https://github.com/yyrtjhgjj-byte/punipuni-kako-lite)"


def fetch(url, retries=3):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            if attempt == retries - 1:
                raise
            print(f"retry {url}: {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))



def derived_id(orig_id):
    """Map an original dat id to a distinct numeric id for the popular-only copy."""
    return str(int(orig_id) + 1)


def make_popular_dat(data, title_bytes):
    """Extract responses referenced by >=3 anchors (>>N) from a dat.

    Returns (dat_bytes, popular_count). Original response numbers and
    anchor counts are prefixed to each body; anchors to included
    responses are renumbered, anchors to excluded ones are bracketed.
    """
    text = data.decode("shift_jis", errors="replace")
    lines = text.splitlines()
    counts = Counter()
    bodies = []
    for line in lines:
        parts = line.split("<>")
        body = parts[3] if len(parts) > 3 else ""
        bodies.append(body)
        for m in re.finditer(r"(?:>>|&gt;&gt;)(\d+)", body):
            counts[int(m.group(1))] += 1
    popular = [n for n in range(1, len(lines) + 1) if counts.get(n, 0) >= 3]
    if not popular:
        popular = [1]
    popular_set = set(popular)
    # Also include the anchor replies themselves (responses that >> a
    # popular response), so the reason it is popular is visible.
    included = set(popular)
    for n, body in enumerate(bodies, start=1):
        for m in re.finditer(r"(?:>>|&gt;&gt;)(\d+)", body):
            if int(m.group(1)) in popular_set:
                included.add(n)
                break
    # Follow anchor chains from included responses with no depth limit,
    # so context is never cut off mid-chain.
    frontier = list(included)
    while frontier:
        n = frontier.pop()
        for m in re.finditer(r"(?:>>|&gt;&gt;)(\d+)", bodies[n - 1]):
            t = int(m.group(1))
            if 1 <= t <= len(lines) and t not in included:
                included.add(t)
                frontier.append(t)
    ordered = sorted(included)
    new_num = {old: i + 1 for i, old in enumerate(ordered)}
    out = []
    for i, n in enumerate(ordered):
        parts = lines[n - 1].split("<>")
        while len(parts) < 4:
            parts.append("")
        body = bodies[n - 1]
        def repl(m):
            target = int(m.group(1))
            if target in new_num:
                return f">>{new_num[target]}"
            return f"[>>{target}]"
        body = re.sub(r"(?:>>|&gt;&gt;)(\d+)", repl, body)
        parts[0] = f"({n})" + parts[0]
        parts[3] = body
        parts = parts[:4]
        if i == 0:
            parts.append(title_bytes.decode("shift_jis", errors="replace") + "'")
        out.append("<>".join(parts))
    return ("\n".join(out) + "\n").encode("shift_jis", errors="replace"), len(ordered)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    ap.add_argument("--keep", type=int, default=KEEP)
    args = ap.parse_args()
    site = args.site
    dat_dir = os.path.join(site, "dat")
    os.makedirs(dat_dir, exist_ok=True)

    def is_genshin(line):
        # Titles sometimes play with entities/variants (e.g. &#x539F;神),
        # so decode entities and also match the Part number pattern.
        title = html.unescape(line.decode("shift_jis", errors="replace"))
        return "原神" in title or re.search(r"総合スレPart2\d{4}", title) is not None

    # Merge archive + live subjects, deduped by dat id. The live line
    # wins (its response count is current); ids are creation epochs, so
    # descending id order is newest-first.
    by_id = {}
    source = {}
    total = 0
    for base in (ORIGIN, LIVE):
        try:
            subject = fetch(f"{base}/subject.txt")
        except Exception as e:
            print(f"subject fetch failed for {base}: {e}", file=sys.stderr)
            continue
        lines = [l for l in subject.split(b"\n") if l.strip()]
        total += len(lines)
        for line in lines:
            if not is_genshin(line):
                continue
            m = re.match(rb"(\d+)\.dat<>", line)
            if not m:
                continue
            tid = m.group(1).decode()
            by_id[tid] = line
            source[tid] = base
    kept_ids = sorted(by_id, key=int, reverse=True)[: args.keep]
    kept = [by_id[i] for i in kept_ids]
    ids = kept_ids
    print(f"origin threads: {total}, keeping: {len(kept)}")

    # SETTING.TXT: copy, only retitle (Shift_JIS bytes)
    try:
        setting = fetch(f"{ORIGIN}/SETTING.TXT")
        title = "BBS_TITLE=ぷにぷに過去ログ軽量版（原神総合・最新100）".encode("shift_jis")
        setting = re.sub(rb"^BBS_TITLE=.*$", title, setting, count=1, flags=re.M)
        with open(os.path.join(site, "SETTING.TXT"), "wb") as f:
            f.write(setting)
    except Exception as e:
        print(f"SETTING.TXT skipped: {e}", file=sys.stderr)

    want = {f"{i}.dat" for i in ids} | {f"{derived_id(i)}.dat" for i in ids}
    have = set(os.listdir(dat_dir))
    missing = sorted({f"{i}.dat" for i in ids} - have)
    # Re-download threads whose response count moved since the local
    # copy (the still-live current thread grows between runs).
    counts = {}
    for line in kept:
        m = re.match(rb"(\d+)\.dat<>.* \((\d+)\)$", line)
        if m:
            counts[m.group(1).decode()] = int(m.group(2))
    for tid, count in counts.items():
        path = os.path.join(dat_dir, f"{tid}.dat")
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            local = sum(1 for _ in f)
        if local != count:
            missing.append(f"{tid}.dat")
    missing = sorted(set(missing))
    stale = sorted(have - want)
    print(f"dat present: {len(have & want)}, missing: {len(missing)}, stale: {len(stale)}")

    def dl(name):
        tid = name[:-4]
        bases = [source.get(tid, ORIGIN)]
        bases += [b for b in (LIVE, ORIGIN) if b not in bases]
        last = None
        for base in bases:
            try:
                data = fetch(f"{base}/dat/{name}", retries=1)
                break
            except Exception as e:
                last = e
        else:
            raise last
        tmp = os.path.join(dat_dir, name + ".tmp")
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, os.path.join(dat_dir, name))
        return name, len(data)

    failed = []
    if missing:
        with ThreadPoolExecutor(max_workers=4) as ex:
            futures = {ex.submit(dl, n): n for n in missing}
            for fut, name in futures.items():
                try:
                    fut.result()
                except Exception as e:
                    failed.append(name)
                    print(f"FAILED {name}: {e}", file=sys.stderr)

    for name in stale:
        os.remove(os.path.join(dat_dir, name))

    with open(os.path.join(site, ".nojekyll"), "w") as f:
        f.write("")
    with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
        f.write(INDEX_HTML)

    # Build popular-only copies and an interleaved subject.txt:
    #   part N'  (responses with >=3 anchors)
    #   part N   (original)
    subject_lines = []
    for line in kept:
        m = re.match(rb"(\d+)\.dat<>(.*) \((\d+)\)$", line)
        if not m:
            continue
        orig_id, title_b, _count = m.group(1).decode(), m.group(2), m.group(3)
        orig_path = os.path.join(dat_dir, f"{orig_id}.dat")
        if not os.path.exists(orig_path):
            continue
        with open(orig_path, "rb") as f:
            data = f.read()
        pop_data, pop_count = make_popular_dat(data, title_b)
        with open(os.path.join(dat_dir, f"{derived_id(orig_id)}.dat"), "wb") as f:
            f.write(pop_data)
        # Report the original count so momentum-sorted browsers keep
        # the popular-only copy next to its original thread.
        subject_lines.append(
            f"{derived_id(orig_id)}.dat<>".encode() + title_b + b"'" + b" (" + _count + b")"
        )
        subject_lines.append(line)
    with open(os.path.join(site, "subject.txt"), "wb") as f:
        f.write(b"\n".join(subject_lines) + b"\n")
    print(f"done. failed downloads: {len(failed)}, subject lines: {len(subject_lines)}")


INDEX_HTML = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<title>ぷにぷに過去ログ軽量版</title></head>
<body>
<h1>ぷにぷに過去ログ軽量版</h1>
<p>公開過去ログ板 <a href="https://bbs.punipuni.eu/kakovaporeon/">bbs.punipuni.eu/kakovaporeon</a>
の原神総合・最新100スレだけをミラーした軽量版です。5ch専用ブラウザ（twinkle等）に外部板として
このURLを登録して読むためのものです。5分ごとに自動更新されます。読み取り専用です。</p>
<p><a href="subject.txt">subject.txt</a></p>
</body></html>
"""

if __name__ == "__main__":
    main()
