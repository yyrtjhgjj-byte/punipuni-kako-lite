#!/usr/bin/env python3
"""Build a lightweight mirror of a public archive board.

Fetches subject.txt from the origin board, keeps only the latest N
threads (the head of subject.txt, which is ordered by most recently
archived), mirrors the corresponding dat files, and removes dat files
that fell out of the trimmed list. All bytes are preserved as-is
(Shift_JIS); nothing is transcoded.
"""
import argparse
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ORIGIN = "https://bbs.punipuni.eu/kakovaporeon"
KEEP = 200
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    ap.add_argument("--keep", type=int, default=KEEP)
    args = ap.parse_args()
    site = args.site
    dat_dir = os.path.join(site, "dat")
    os.makedirs(dat_dir, exist_ok=True)

    subject = fetch(f"{ORIGIN}/subject.txt")
    lines = [l for l in subject.split(b"\n") if l.strip()]
    total = len(lines)
    kept = [l for l in lines if KEYWORD in l][: args.keep]
    ids = []
    for line in kept:
        m = re.match(rb"(\d+)\.dat<>", line)
        if m:
            ids.append(m.group(1).decode())
    print(f"origin threads: {total}, keeping: {len(kept)}")

    with open(os.path.join(site, "subject.txt"), "wb") as f:
        f.write(b"\n".join(kept) + b"\n")

    # SETTING.TXT: copy, only retitle (Shift_JIS bytes)
    try:
        setting = fetch(f"{ORIGIN}/SETTING.TXT")
        title = "BBS_TITLE=ぷにぷに過去ログ軽量版（原神総合・最新200）".encode("shift_jis")
        setting = re.sub(rb"^BBS_TITLE=.*$", title, setting, count=1, flags=re.M)
        with open(os.path.join(site, "SETTING.TXT"), "wb") as f:
            f.write(setting)
    except Exception as e:
        print(f"SETTING.TXT skipped: {e}", file=sys.stderr)

    want = {f"{i}.dat" for i in ids}
    have = set(os.listdir(dat_dir))
    missing = sorted(want - have)
    stale = sorted(have - want)
    print(f"dat present: {len(have & want)}, missing: {len(missing)}, stale: {len(stale)}")

    def dl(name):
        data = fetch(f"{ORIGIN}/dat/{name}")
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

    print(f"done. failed downloads: {len(failed)}")
    if failed:
        # Drop failed threads from subject.txt so browsers don't hit 404s
        ok_ids = {n[:-4] for n in os.listdir(dat_dir)}
        kept = [l for l in kept if re.match(rb"(\d+)\.dat<>", l).group(1).decode() in ok_ids]
        with open(os.path.join(site, "subject.txt"), "wb") as f:
            f.write(b"\n".join(kept) + b"\n")
        print(f"subject.txt trimmed to {len(kept)} available threads")


INDEX_HTML = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<title>ぷにぷに過去ログ軽量版</title></head>
<body>
<h1>ぷにぷに過去ログ軽量版</h1>
<p>公開過去ログ板 <a href="https://bbs.punipuni.eu/kakovaporeon/">bbs.punipuni.eu/kakovaporeon</a>
の原神総合・最新200スレだけをミラーした軽量版です。5ch専用ブラウザ（twinkle等）に外部板として
このURLを登録して読むためのものです。5分ごとに自動更新されます。読み取り専用です。</p>
<p><a href="subject.txt">subject.txt</a></p>
</body></html>
"""

if __name__ == "__main__":
    main()
