# -*- coding: utf-8 -*-
"""句子偏移属性测试（AC2）与短正文标记（AC3）。"""
import json, os, sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from intel_extract.extractor import extract_article, split_sentences

IDX = json.load(open(os.path.join(ROOT, "fixtures_index.json"), encoding="utf-8"))


@pytest.mark.parametrize("item", IDX["normal"], ids=[i["id"] for i in IDX["normal"]])
def test_offsets_consistent(item):
    html = open(os.path.join(ROOT, "fixtures_html", item["id"] + ".html"), encoding="utf-8").read()
    art = extract_article(html, {})
    text = art.body_text
    prev_end = -1
    for s in art.body_sentences:
        assert 0 <= s["start"] < s["end"] <= len(text)
        assert s["start"] >= prev_end
        prev_end = s["end"]
        assert text[s["start"]:s["end"]].strip() != ""
    assert [s["idx"] for s in art.body_sentences] == list(range(len(art.body_sentences)))
    joined = "".join(text[s["start"]:s["end"]] for s in art.body_sentences)
    assert joined.replace("\n", "") == text.replace("\n", "")


def test_split_is_deterministic_and_lossless():
    t = "第一句。第二句！第三句？\n第四句；第五句"
    got = split_sentences(t)
    assert [t[g["start"]:g["end"]] for g in got] == ["第一句。", "第二句！", "第三句？", "第四句；", "第五句"]


def test_property_over_synthetic_texts():
    import random
    rnd = random.Random(7)
    frag = ["会员企业", "数据中台", "。", "！", "？", "，", "\n", "；"]
    for _ in range(200):
        t = "".join(rnd.choice(frag) for _ in range(rnd.randint(1, 60)))
        for s in split_sentences(t):
            assert t[s["start"]:s["end"]].strip() != ""


@pytest.mark.parametrize("fid", IDX["short"])
def test_short_body_marked_failed(fid):
    html = open(os.path.join(ROOT, "fixtures_html", fid + ".html"), encoding="utf-8").read()
    art = extract_article(html, {})
    assert art.extraction_failed is True
    assert art.body_sentences == []


def test_script_and_style_removed():
    html = open(os.path.join(ROOT, "fixtures_html", "F01.html"), encoding="utf-8").read()
    art = extract_article(html, {})
    assert "SHOULD_NOT_RUN" not in art.body_text
    assert "color:#999" not in art.body_text
    assert "打印" not in art.body_text
    assert "字号" not in art.body_text
    assert "相关推荐" not in art.body_text
    assert "版权所有" not in art.body_text


def test_source_selector_override():
    html = ("<html><head><title>T</title></head><body>"
            "<div class='main'><p>" + "正文段落内容足够长" * 10 + "</p></div>"
            "<div class='side'><p>侧栏内容不该被当成正文</p></div></body></html>")
    art = extract_article(html, {"body": "div.main"})
    assert "侧栏" not in art.body_text
    assert "正文段落内容" in art.body_text
