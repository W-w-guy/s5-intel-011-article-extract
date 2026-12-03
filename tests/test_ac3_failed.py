# -*- coding: utf-8 -*-
"""AC3：正文不足 100 字的页面标记为 extraction_failed（有测试）。

★ 边界：如果只测「9~10 字的短页面被判失败」与「600+ 字的正常页不被判失败」，
  把门槛 100 改成 99 或 101 都不会让任何用例变红——两种数据离边界都太远。
  所以这里专门构造 99 / 100 / 101 三个长度的页面：
      99 字  -> 必须 failed（严格小于 100 才算不足）
      100 字 -> 必须 **不** failed（刚好 100 不算「不足」）
      101 字 -> 必须不 failed
  再把 failed 时「body_sentences 必须清空」也断言上，防「标记了失败却还留着句子」。
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from intel_extract.extractor import extract_article  # noqa: E402

IDX = json.load(open(os.path.join(HERE, "fixtures_index.json"), encoding="utf-8"))


def _html(fid):
    return open(os.path.join(HERE, "fixtures_html", fid + ".html"), encoding="utf-8").read()


def _mk(n):
    """构造正文恰为 n 个字符的页面。"""
    t = "示例内容" * (n // 4) + "甲" * (n % 4)
    assert len(t) == n
    return ('<html><body><div class="content"><p>%s</p></div></body></html>' % t)


def test_short_pages_marked_failed():
    for fid in IDX["short"]:
        art = extract_article(_html(fid), {})
        assert art.extraction_failed is True, (fid, len(art.body_text))
        assert art.body_sentences == [], (fid, art.body_sentences)


def test_boundary_99_is_failed():
    art = extract_article(_mk(99), {})
    assert len(art.body_text) == 99, len(art.body_text)
    assert art.extraction_failed is True
    assert art.body_sentences == []


def test_boundary_100_is_not_failed():
    """刚好 100 字不算「不足 100 字」——这条专抓把 `<` 写成 `<=` 的变异。"""
    art = extract_article(_mk(100), {})
    assert len(art.body_text) == 100, len(art.body_text)
    assert art.extraction_failed is False
    assert len(art.body_sentences) >= 1


def test_boundary_101_is_not_failed():
    art = extract_article(_mk(101), {})
    assert art.extraction_failed is False


def test_all_15_normal_fixtures_not_failed():
    """反证：15 个正常夹具一个都不许被误判为失败。"""
    bad = []
    for it in IDX["normal"]:
        art = extract_article(_html(it["id"]), {})
        if art.extraction_failed:
            bad.append((it["id"], len(art.body_text)))
    assert not bad, bad
