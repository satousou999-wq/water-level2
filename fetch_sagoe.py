#!/usr/bin/env python3
"""川の防災情報から砂越観測所の10分水位を取得し、CSVに追記する。
実行: python fetch_sagoe.py [出力フォルダ(省略時 ./data)]
10分に1回程度の実行を想定（それより頻繁に取得しないこと）。標準ライブラリのみ。
"""
import csv, json, sys, time, urllib.request
from pathlib import Path

BASE = "https://www.river.go.jp/kawabou/file"
OBS = "2105500400006"                      # 砂越（ofcCd 21055 / 水位 / obsCd 6）
UA = "sagoe-water-level/0.1 (personal project)"


def get_json(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def parse(d):
    """tmlist JSON -> [(obsTime, stage_m, stgCcd), ...] 古い順"""
    rows = [(v["obsTime"], v["stg"], v.get("stgCcd", 0))
            for v in d.get("min10Values", []) if v.get("stg") is not None]
    return sorted(rows)


def main(out="data"):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    cur = get_json(f"{BASE}/system/tmCrntTime.json")["crntObsTime"]   # 例 "2026/12/17 16:10"
    ymd, hm = cur.split(" ")
    url = f"{BASE}/files/tmlist/stg/{ymd.replace('/', '')}/{hm.replace(':', '')}/{OBS}.json"
    rows = parse(get_json(url))

    csv_path = out / "sagoe_10min.csv"
    old = {}
    if csv_path.exists():
        with open(csv_path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                old[r["obs_time"]] = (r["obs_time"], float(r["stage_m"]), int(r["flag"]))
    new = 0
    for r in rows:
        if r[0] not in old:
            new += 1
        old[r[0]] = r                                  # 同じ時刻は最新値で上書き
    merged = sorted(old.values())
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["obs_time", "stage_m", "flag"]); w.writerows(merged)

    latest = {"updated": cur, "obsTime": merged[-1][0], "stage": merged[-1][1],
              "series": [{"t": t, "v": v} for t, v, _ in merged[-144:]]}   # 直近24時間分
    (out / "latest.json").write_text(json.dumps(latest, ensure_ascii=False), encoding="utf-8")
    print(f"{cur}: +{new} rows, latest {merged[-1][0]} = {merged[-1][1]} m")


if __name__ == "__main__":
    main(*sys.argv[1:2])
