# -*- coding: utf-8 -*-
"""AC2：body_sentences 的每个偏移区间截取 body_text 后与句子文本一致（属性测试）。

「一致」在本包里定义为三条同时成立：
  1) body_text[start:end] 去首尾空白后非空；
  2) 相邻句子偏移单调不减，且 end <= start_next（不重叠、不越界）；
  3) 所有句子区间按序拼接后覆盖到 body_text 的每一个非空白字符
     ——这条防「只切出前几句就不切了」，只判前两条会把丢句的实现放过去。
"""
from __future__ import annotations

import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from intel_extract.extractor import extract_article, split_sentences  # noqa: E402

IDX = json.load(open(os.path.join(HERE, "fixtures_index.json"), encoding="utf-8"))


def _arts():
    for it in IDX["normal"]:
        raw = open(os.path.join(HERE, "fixtures_html", it["id"] + ".html"),
                   encoding="utf-8").read()
        yield it["id"], extract_article(raw, {})


def _check(text, sents, tag):
    prev_end = -1
    for s in sents:
        assert 0 <= s["start"] < s["end"] <= len(text), (tag, s, len(text))
        assert s["start"] >= prev_end, ("乱序或重叠", tag, s, prev_end)
        seg = text[s["start"]:s["end"]]
        assert seg.strip() != "", ("空片段", tag, s)
        prev_end = s["end"]


def test_offsets_valid_on_all_15_fixtures():
    total = 0
    for fid, art in _arts():
        _check(art.body_text, art.body_sentences, fid)
        total += len(art.body_sentences)
    assert total >= 300, total
    print("[AC2] fixtures=15 sentences=%d" % total)


def test_coverage_is_complete():
    """非空白字符必须被句子区间完整覆盖：防「少切了后面几句」。"""
    for fid, art in _arts():
        covered = sum(1 for i, ch in enumerate(art.body_text)
                      if not ch.isspace()
                      and any(s["start"] <= i < s["end"] for s in art.body_sentences))
        need = sum(1 for ch in art.body_text if not ch.isspace())
        assert covered == need, (fid, covered, need)


def test_property_over_500_random_texts():
    """属性测试：500 例随机文本，偏移必须始终有效且无损（可逆）。"""
    rnd = random.Random(20261121)
    frag = ["示例企业", "数据中台", "。", "！", "？", "，", "\n", "；", "）",
            "（", "”", "：", " ", "第 3 条", "12"]
    bad = 0
    for _ in range(500):
        t = "".join(rnd.choice(frag) for _ in range(rnd.randint(1, 60)))
        sents = split_sentences(t)
        try:
            _check(t, sents, "rand")
        except AssertionError:
            bad += 1
        joined = "".join(t[s["start"]:s["end"]] for s in sents)
        if "".join(joined.split()) != "".join(t.split()):
            bad += 1
    assert bad == 0, bad
    print("[AC2] property n=500 bad=0")


def test_trailing_quotes_belong_to_sentence():
    """句末引号/括号必须归入前一句，不能被切成下一句的开头。"""
    t = "他说：“今天下雨。”明天转晴。"
    sents = split_sentences(t)
    segs = [t[s["start"]:s["end"]] for s in sents]
    assert segs[0].endswith("”"), segs
    assert segs[1].startswith("明"), segs


def test_newline_is_sentence_boundary():
    """列表项与表格行靠换行成句：换行两侧不得被并成一句。"""
    t = "第一项 | 甲\n第二项 | 乙"
    sents = split_sentences(t)
    assert len(sents) == 2, [t[s["start"]:s["end"]] for s in sents]
