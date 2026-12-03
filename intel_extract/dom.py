# -*- coding: utf-8 -*-
"""轻量 DOM：解析 HTML 为一个只保留结构的树。零第三方依赖、零网络、不执行 JS。"""
from __future__ import annotations
import re
from html.parser import HTMLParser

VOID = {"br", "img", "hr", "meta", "link", "input", "source", "area", "base", "col", "embed"}
DROP_TAGS = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form",
             "button", "select", "textarea", "svg", "iframe", "template", "title"}
DROP_HINT = ("share", "related", "recommend", "comment", "print", "fontsize", "font-size",
             "toolbar", "breadcrumb", "advert", "social", "qrcode", "copyright", "sidebar",
             "attachment", "byline", "meta", "author", "source-line", "date-line")


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or {})
        self.children = []
        self.parent = parent


class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.cur = self.root
        self.doc_title = ""
        self.meta = {}
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        a = dict(attrs)
        if tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key and a.get("content"):
                self.meta.setdefault(key, a["content"])
            return
        if tag == "title":
            self._in_title = True
            return
        n = Node(tag, a, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag.lower(), dict(attrs), self.cur))

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
            return
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        if self._in_title:
            self.doc_title += data
            return
        if data.strip():
            self.cur.children.append(data)


def parse(html: str) -> Builder:
    b = Builder()
    b.feed(html)
    b.close()
    return b


def is_dropped(node: Node) -> bool:
    if node.tag in DROP_TAGS:
        return True
    hint = ((node.attrs.get("class") or "") + " " + (node.attrs.get("id") or "")).lower()
    return any(h in hint for h in DROP_HINT)


def inline_text(node) -> str:
    """取一个节点的行内文本（不产生换行）。"""
    out = []

    def walk(n):
        if isinstance(n, str):
            out.append(n)
            return
        if is_dropped(n):
            return
        if n.tag == "br":
            out.append(" ")
            return
        for c in n.children:
            walk(c)

    walk(node)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def find_all(node, tag):
    for c in node.children:
        if isinstance(c, str):
            continue
        if c.tag == tag:
            yield c
        yield from find_all(c, tag)


def find_first_in(node, tag):
    """在 node 子树里找第一个 tag，跳过被丢弃的子树（脚本/导航/页脚等）。"""
    for c in node.children:
        if isinstance(c, str) or is_dropped(c):
            continue
        if c.tag == tag:
            return c
        got = find_first_in(c, tag)
        if got is not None:
            return got
    return None


def find_first(node, tag):
    for c in find_all(node, tag):
        return c
    return None

