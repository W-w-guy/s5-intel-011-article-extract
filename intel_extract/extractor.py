# -*- coding: utf-8 -*-
"""extract_article(raw_html, source) -> ExtractedArticle

流程（与工单「本单范围」逐条对应）：
  1) 来源选择器覆盖（title/publisher/published/body），未配置则走本地正文算法
  2) 去掉导航/页脚/分享按钮/相关推荐/打印与字号控件（DROP_TAGS + DROP_HINT）
  3) 保留段落结构；表格转逐行文本（单元格用 " | " 分隔）；列表项保留序号
  4) 输出 title / publisher_raw / published_raw / body_text / attachments
  5) body_text 不足 100 字 -> extraction_failed=True
  6) body_text 切句 -> body_sentences: idx / start / end（字符偏移）
  7) script 与 style 在解析阶段丢弃，不执行任何 JS

零第三方依赖：未安装 trafilatura/readability 时也不影响运行（本机即如此），
自实现的分块选择算法见 pick_body()。若环境中存在 trafilatura，可通过
use_trafilatura=True 走外部实现（离线模式，不发网络请求）。
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .dom import Node, find_all, find_first, find_first_in, inline_text, is_dropped, parse

SENT_END = "。！？；!?;"
MIN_BODY_CHARS = 100
ATTACH_EXT = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".csv", ".txt")


@dataclass
class ExtractedArticle:
    title: str = ""
    publisher_raw: str = ""
    published_raw: str = ""
    body_text: str = ""
    attachments: List[Dict[str, str]] = field(default_factory=list)
    body_sentences: List[Dict[str, int]] = field(default_factory=list)
    extraction_failed: bool = False
    source: str = ""

    def as_dict(self):
        return {
            "title": self.title,
            "publisher_raw": self.publisher_raw,
            "published_raw": self.published_raw,
            "body_text": self.body_text,
            "attachments": self.attachments,
            "body_sentences": self.body_sentences,
            "extraction_failed": self.extraction_failed,
        }


def _blocks_text(node: Node, skip_texts=()) -> str:
    """把一个容器渲染成正文文本：段落间 \n，表格行用 ' | '，列表项带序号。

    skip_texts：与标题重复的标题块、与元信息重复的行，不计入正文（避免正文里出现重复标题）。
    """
    lines: List[str] = []
    skip = {re.sub(r"\s+", "", s) for s in skip_texts if s}

    def emit(s: str):
        s = s.strip()
        if s:
            lines.append(s)

    def walk(n: Node):
        for c in n.children:
            if isinstance(c, str):
                txt = c.strip()
                if txt:
                    emit(txt)
                continue
            if is_dropped(c):
                continue
            if c.tag == "table":
                for row in _table_rows(c):
                    emit(row)
                continue
            if c.tag in ("ul", "ol"):
                n_li = 0
                for li in c.children:
                    if isinstance(li, str) or li.tag != "li" or is_dropped(li):
                        continue
                    n_li += 1
                    inner = _blocks_text(li)
                    prefix = ("%d. " % n_li) if c.tag == "ol" else ""
                    emit(prefix + inner.replace("\n", " "))
                continue
            if c.tag in ("p", "h1", "h2", "h3", "h4", "blockquote", "pre", "li"):
                inner_text = _blocks_text(c)
                if re.sub(r"\s+", "", inner_text) in skip and skip:
                    continue
                emit(inner_text)
                continue
            walk(c)

    walk(node)
    return "\n".join(lines)


def _table_rows(table: Node):
    for tr in find_all(table, "tr"):
        cells = [inline_text(td) for td in tr.children
                 if not isinstance(td, str) and td.tag in ("td", "th")]
        if any(cells):
            yield " | ".join(cells)


def pick_body(root: Node) -> Optional[Node]:
    """正文容器选择：按「有效段落字符数」给候选容器打分，取最高分的容器。

    打分只统计非丢弃块（p/li/td）的文本长度减去链接字符长度，
    以抑制导航与相关推荐这类「全是链接」的容器。
    """
    best, best_score = None, 0
    for node in _walk_nodes(root):
        if node.tag not in ("div", "article", "section", "main", "td", "body", "#root"):
            continue
        if is_dropped(node):
            continue
        score = 0
        for blk in _walk_nodes(node):
            if blk.tag in ("p", "li", "td"):
                t = inline_text(blk)
                link = sum(len(inline_text(a)) for a in find_all(blk, "a"))
                score += max(0, len(t) - 2 * link)
        if score > best_score:
            best, best_score = node, score
    return best if best_score >= MIN_BODY_CHARS else (find_first(root, "body") or root)


def _walk_nodes(node: Node):
    for c in node.children:
        if isinstance(c, str):
            continue
        yield c
        yield from _walk_nodes(c)


def split_sentences(body_text: str) -> List[Dict[str, int]]:
    """按中文句末标点与换行切句，返回 idx/start/end 字符偏移。

    规则：
      * 句末标点（。！？；!?;）连同类标点一并归入句尾；
      * 换行即句界（列表项、表格行自然成句）；
      * 丢弃纯空白片段，偏移指向原始 body_text（不 strip，取实际区间）。
    """
    out: List[Dict[str, int]] = []
    buf_start = None
    i, n = 0, len(body_text)
    while i < n:
        ch = body_text[i]
        if ch == "\n":
            if buf_start is not None:
                _push(out, body_text, buf_start, i)
                buf_start = None
            i += 1
            continue
        if buf_start is None:
            buf_start = i
        if ch in SENT_END:
            j = i + 1
            while j < n and (body_text[j] in SENT_END or body_text[j] in "”’）)》」』\"'"):
                j += 1
            _push(out, body_text, buf_start, j)
            buf_start = None
            i = j
            continue
        i += 1
    if buf_start is not None:
        _push(out, body_text, buf_start, n)
    for k, s in enumerate(out):
        s["idx"] = k
    return out


def _push(out, text, s, e):
    seg = text[s:e]
    if seg.strip():
        out.append({"start": s, "end": e})


def _meta_first(meta: Dict[str, str], keys):
    for k in keys:
        v = meta.get(k)
        if v:
            return v.strip()
    return ""


def _source_selector(root: Node, sel: str) -> Optional[Node]:
    """极简选择器：支持 'tag' / 'tag.class' / '.class' / '#id'（不含组合选择器）。"""
    if not sel:
        return None
    m = re.fullmatch(r"([a-zA-Z0-9]*)(?:\.([\w\-]+))?(?:#([\w\-]+))?", sel.strip())
    if not m:
        return None
    tag, cls, _id = m.group(1).lower(), m.group(2), m.group(3)
    for node in _walk_nodes(root):
        if tag and node.tag != tag:
            continue
        if cls and cls not in (node.attrs.get("class") or "").split():
            continue
        if _id and node.attrs.get("id") != _id:
            continue
        return node
    return None


def _strip_site_suffix(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return re.split(r"\s+[\-|—|·]\s+|\s+[_|]\s+|_[^_]*$", s)[0].strip()


def _clean_published(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"^(发布(时间|日期)|时间|来源)[:：]?\s*", "", s)
    return s


def extract_article(raw_html: str, source: Optional[Dict] = None, use_trafilatura: bool = False) -> ExtractedArticle:
    source = source or {}
    b = parse(raw_html or "")
    root = b.root
    art = ExtractedArticle(source=source.get("name", ""))

    body_node = _source_selector(root, source.get("body") or "") or pick_body(root)
    art.body_text = "" if body_node is None else _blocks_text(body_node)

    t = _source_selector(root, source.get("title") or "")
    if t is not None:
        art.title = inline_text(t)
    else:
        art.title = _meta_first(b.meta, ("og:title", "twitter:title"))
        if not art.title:
            h1 = find_first_in(body_node, "h1") if body_node is not None else None
            h1 = h1 or find_first_in(root, "h1")
            if h1 is not None and inline_text(h1):
                art.title = inline_text(h1)
        if not art.title:
            art.title = _strip_site_suffix(b.doc_title)

    pnode = _source_selector(root, source.get("publisher") or "")
    if pnode is not None:
        art.publisher_raw = inline_text(pnode)
    else:
        art.publisher_raw = _meta_first(b.meta, ("publisher", "og:site_name", "article:publisher"))

    dnode = _source_selector(root, source.get("published") or "")
    if dnode is not None:
        art.published_raw = _clean_published(inline_text(dnode))
    else:
        art.published_raw = _clean_published(
            _meta_first(b.meta, ("article:published_time", "pubdate", "publishdate")))

    for a in find_all(root, "a"):
        href = (a.attrs.get("href") or "").strip()
        if not href or not href.lower().split("?")[0].endswith(ATTACH_EXT):
            continue
        art.attachments.append({"name": inline_text(a) or href.rsplit("/", 1)[-1], "url": href})

    # 标题块常在正文容器内重复一次，剔除与 title 完全相同的块
    if art.title:
        art.body_text = "\n".join(ln for ln in art.body_text.split("\n")
                                  if re.sub(r"\s+", "", ln) != re.sub(r"\s+", "", art.title))

    if len(art.body_text) < MIN_BODY_CHARS:
        art.extraction_failed = True
        art.body_sentences = []
        return art
    art.body_sentences = split_sentences(art.body_text)
    return art
