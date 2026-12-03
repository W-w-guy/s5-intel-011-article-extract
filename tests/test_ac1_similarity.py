# -*- coding: utf-8 -*-
"""AC1：15 个虚构夹具的正文与期望结果字符级相似度 >= 0.95。

期望结果由 tools/gen_fixtures.py 按 spec 直出（不调用被测提取器），
所以这个相似度是「实现 vs 独立期望」的比对，不是自证自话。

★ 边界：AC1 原文写的是 >= 0.95，但本包实测 15/15 都是 1.0000（逐字一致）。
  只断言 >= 0.95 的话，把相似度门槛从 0.95 改到 0.90 也不会有用例变红，
  所以另有一条断言锁住「15 条全部恰好 1.0」——它能区分「恰好达标」与「勉强达标」。
"""
from __future__ import annotations

import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from intel_extract.extractor import extract_article  # noqa: E402

IDX = json.load(open(os.path.join(HERE, "fixtures_index.json"), encoding="utf-8"))


def _html(fid):
    return open(os.path.join(HERE, "fixtures_html", fid + ".html"), encoding="utf-8").read()


def _exp(fid):
    return json.load(open(os.path.join(HERE, "fixtures_expected", fid + ".json"),
                          encoding="utf-8"))


def _sims():
    out = []
    for it in IDX["normal"]:
        art = extract_article(_html(it["id"]), {})
        r = difflib.SequenceMatcher(None, art.body_text, _exp(it["id"])["body_text"]).ratio()
        out.append((it["id"], r))
    return out


def test_fixture_count_is_15():
    """夹具数必须恰为工单点名的 15 个（不是「至少几个」）。"""
    assert len(IDX["normal"]) == 15, IDX["normal"]
    assert len(set(i["id"] for i in IDX["normal"])) == 15


def test_every_fixture_similarity_at_least_095():
    sims = _sims()
    worst = min(s for _, s in sims)
    assert worst >= 0.95, "min=%.6f %r" % (worst, [x for x in sims if x[1] < 0.95])
    print("[AC1] n=%d sim_min=%.4f sim_avg=%.4f"
          % (len(sims), worst, sum(s for _, s in sims) / len(sims)))


def test_similarity_is_exactly_one_for_all_15():
    """实测逐字一致：这条把「恰好 1.0」与「勉强 0.95」区分开。"""
    sims = _sims()
    bad = [(i, round(s, 6)) for i, s in sims if s != 1.0]
    assert not bad, bad


def test_boundary_threshold_discriminates():
    """反证：把期望正文改动 6% 的字符后，相似度必须掉到 0.95 以下。

    这条证明 0.95 这个门槛在本数据上真的会红——不是恒真的装饰。
    """
    art = extract_article(_html(IDX["normal"][0]["id"]), {})
    exp = _exp(IDX["normal"][0]["id"])["body_text"]
    n = len(exp)
    k = max(1, int(n * 0.06))
    mutated = exp[:k] + ("X" * 0) + exp[k:]
    # 真改成不同字符
    mutated = ("异" * k) + exp[k:]
    r = difflib.SequenceMatcher(None, art.body_text, mutated).ratio()
    assert r < 0.95, "改动 %d/%d 字符后相似度仍为 %.4f，门槛失效" % (k, n, r)
