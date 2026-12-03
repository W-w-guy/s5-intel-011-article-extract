# -*- coding: utf-8 -*-
"""AC1 评测脚本：15 个虚构夹具的正文与期望结果字符级相似度。

用法：
    python tools/eval_similarity.py          # 打印逐条相似度与汇总
    python tools/eval_similarity.py --min 0.95   # 低于门槛则 rc=1

判据来自工单 AC1 原文「15 个虚构夹具的正文与期望结果字符级相似度 >= 0.95」。
期望结果 fixtures_expected/*.json 由 tools/gen_fixtures.py 按 spec 直出，
不调用被测提取器，所以这是「实现 vs 独立期望」的比对。
"""
from __future__ import annotations

import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from intel_extract.extractor import extract_article  # noqa: E402


def main(argv):
    threshold = 0.95
    if "--min" in argv:
        threshold = float(argv[argv.index("--min") + 1])
    idx = json.load(open(os.path.join(HERE, "fixtures_index.json"), encoding="utf-8"))
    rows = []
    for it in idx["normal"]:
        html = open(os.path.join(HERE, "fixtures_html", it["id"] + ".html"),
                    encoding="utf-8").read()
        exp = json.load(open(os.path.join(HERE, "fixtures_expected", it["id"] + ".json"),
                             encoding="utf-8"))["body_text"]
        art = extract_article(html, {})
        rows.append((it["id"], difflib.SequenceMatcher(None, art.body_text, exp).ratio(),
                     len(exp), len(art.body_text)))
    for fid, s, ln_e, ln_a in rows:
        print("  %s  sim=%.6f  expected_chars=%d  actual_chars=%d" % (fid, s, ln_e, ln_a))
    mn = min(r[1] for r in rows)
    av = sum(r[1] for r in rows) / len(rows)
    ok = mn >= threshold
    print("AC1 n=%d sim_min=%.4f sim_avg=%.4f threshold=%.2f -> %s"
          % (len(rows), mn, av, threshold, "PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
