# -*- coding: utf-8 -*-
"""生成 15 个虚构政策/新闻页面夹具 + 期望正文（夹具与期望都来自同一份 spec，
期望由 spec 直接拼接得出，不调用待测提取器 —— 保证校验不是自证）。

另生成 2 个正文不足 100 字的短页面，用于 AC3。

★ 所有文件一律 `newline="\n"` 写：Python 在 Windows 用文本模式写文件默认 CRLF，
  同一份脚本在 Linux 重跑就产出 LF —— 于是「重跑后逐字节不变」这条断言在
  Windows 通过、在 Ubuntu 必挂（实测踩过：fixtures_index.json 与两个 html 变 CRLF→LF）。
  显式指定换行符后，两平台产出逐字节相同，跨平台比对才有意义。
"""
import json, os, random, html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_H = os.path.join(ROOT, "fixtures_html")
OUT_E = os.path.join(ROOT, "fixtures_expected")

PUBS = ["云栖市商务局（虚构）", "示例日报（虚构）", "产业观察网（虚构）", "临江市发改委（虚构）"]
DATES = ["2026-03-12 09:00", "2026-04-08 15:30", "2026-05-20 10:15", "2026-06-11 16:45"]
TOPICS = [
    "关于支持示例行业数字化升级的若干措施",
    "关于规范会员企业数据使用的指导意见",
    "关于开展中小企业资源对接试点工作的通知",
    "关于推进产业园区智慧化改造的实施意见",
    "关于优化企业服务窗口办事流程的公告",
]


def para(rnd, n_char):
    pool = ["会员企业", "数据中台", "资源对接", "服务窗口", "产业园区", "试点范围", "运营主体",
            "备案材料", "审核时限", "协同机制", "指标口径", "责任分工", "资金保障", "培训计划",
            "验收标准", "公示渠道", "异议处理", "抽查比例", "台账管理", "季度评估"]
    out = []
    while sum(len(x) for x in out) < n_char:
        out.append(rnd.choice(pool))
        if rnd.random() < 0.35:
            out.append("，")
        elif rnd.random() < 0.25:
            out.append("。")
        else:
            out.append("要")
    return "".join(out).rstrip("，。")


def make_spec(rnd, i):
    title = TOPICS[i % len(TOPICS)] + "（第 %d 号）" % (i + 1)
    pub = PUBS[i % len(PUBS)]
    date = DATES[i % len(DATES)]
    blocks = []
    blocks.append(("p", para(rnd, 120)))
    blocks.append(("p", para(rnd, 160)))
    rows = [["事项", "责任单位", "完成时限"],
            ["备案受理", "市商务局（虚构）", "2026-04-30"],
            ["系统对接", "运营主体", "2026-06-30"],
            ["抽查评估", "第三方机构（虚构）", "2026-09-30"]]
    blocks.append(("table", rows))
    blocks.append(("p", para(rnd, 140)))
    blocks.append(("list", ["申请单位须提交备案表一式两份", "运营主体须在 30 日内完成系统对接", "抽查比例不低于 5%"], True))
    blocks.append(("p", para(rnd, 100)))
    if i % 3 == 0:
        blocks.append(("list", ["本通知自发布之日起施行", "由市商务局（虚构）负责解释"], False))
    return {"id": "F%02d" % (i + 1), "title": title, "publisher": pub, "published": date,
            "blocks": blocks}


def expected_text(spec):
    lines = []
    for blk in spec["blocks"]:
        kind, val = blk[0], blk[1]
        if kind == "p":
            lines.append(val)
        elif kind == "table":
            for row in val:
                lines.append(" | ".join(row))
        elif kind == "list":
            items, ordered = blk[1], blk[2]
            for n, it in enumerate(items, 1):
                lines.append(("%d. " % n if ordered else "") + it)
    return "\n".join(lines)


def render_html(spec, rnd):
    e = html.escape
    nav = "\n".join('      <li><a href="/nav/%d">栏目%d</a></li>' % (k, k) for k in range(1, 6))
    related = "\n".join('      <li><a href="/rel/%d">相关推荐标题 %d</a></li>' % (k, k) for k in range(1, 4))
    body_parts = []
    for blk in spec["blocks"]:
        kind, val = blk[0], blk[1]
        if kind == "p":
            body_parts.append("      <p>%s</p>" % e(val))
        elif kind == "table":
            rows = "".join("<tr>" + "".join("<td>%s</td>" % e(c) for c in row) + "</tr>" for row in val)
            body_parts.append("      <table><tbody>%s</tbody></table>" % rows)
        elif kind == "list":
            items, ordered = blk[1], blk[2]
            tag = "ol" if ordered else "ul"
            lis = "".join("<li>%s</li>" % e(it) for it in items)
            body_parts.append("      <%s>%s</%s>" % (tag, lis, tag))
    return """<!DOCTYPE html>
<html lang="zh-CN"><head>
  <meta charset="utf-8">
  <title>%(title)s - 示例站（虚构）</title>
  <meta name="publisher" content="%(pub)s">
  <meta name="article:published_time" content="%(date)s">
  <script>window.__track = function(){ return "SHOULD_NOT_RUN"; };</script>
  <style>.share{color:#999}</style>
</head><body>
  <header id="top">
    <h1>示例站（虚构）</h1>
    <nav><ul>
%(nav)s
    </ul></nav>
  </header>
  <div class="toolbar">
    <button onclick="print()">打印</button>
    <span class="fontsize">字号：<a href="?size=l">大</a> <a href="?size=s">小</a></span>
    <div class="share">分享到：<a href="/share/wx">微信</a> <a href="/share/wb">微博</a></div>
  </div>
  <div class="content" id="main">
    <h2>%(title)s</h2>
    <div class="meta">发布机构：%(pub)s　发布时间：%(date)s</div>
%(body)s
    <div class="attachments">
      <p>附件：<a href="/files/notice_%(idx)s.pdf">通知全文.pdf</a>
      <a href="/files/form_%(idx)s.docx">备案表.docx</a></p>
    </div>
  </div>
  <div class="related"><h3>相关推荐</h3><ul>
%(related)s
  </ul></div>
  <footer class="copyright">版权所有 示例站（虚构）</footer>
</body></html>
""" % {"title": e(spec["title"]), "pub": e(spec["publisher"]), "date": e(spec["published"]),
       "nav": nav, "related": related, "body": "\n".join(body_parts), "idx": spec["id"][1:]}


SHORT = [
    ("S01", "简讯：示例业务系统上线试运行", "本平台已上线试运行。", 20),
    ("S02", "简讯：系统维护通知", "系统将于本周维护。", 15),
]


def main():
    os.makedirs(OUT_H, exist_ok=True)
    os.makedirs(OUT_E, exist_ok=True)
    rnd = random.Random(20261121)
    index = []
    for i in range(15):
        spec = make_spec(rnd, i)
        hp = os.path.join(OUT_H, "%s.html" % spec["id"])
        with open(hp, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_html(spec, rnd))
        exp = {"id": spec["id"], "title": spec["title"], "publisher_raw": spec["publisher"],
               "published_raw": spec["published"], "body_text": expected_text(spec),
               "attachments": [
                   {"name": "通知全文.pdf", "url": "/files/notice_%s.pdf" % spec["id"][1:]},
                   {"name": "备案表.docx", "url": "/files/form_%s.docx" % spec["id"][1:]}]}
        with open(os.path.join(OUT_E, "%s.json" % spec["id"]), "w", encoding="utf-8", newline="\n") as f:
            json.dump(exp, f, ensure_ascii=False, indent=1)
        index.append({"id": spec["id"], "file": "%s.html" % spec["id"], "chars": len(exp["body_text"])})
    for tag, title, text, _n in SHORT:
        body = "    <p>%s</p>" % text
        with open(os.path.join(OUT_H, "%s.html" % tag), "w", encoding="utf-8", newline="\n") as f:
            f.write("<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>%s</title></head><body>"
                    "<div class=\"content\">%s</div></body></html>" % (title, body))
    with open(os.path.join(ROOT, "fixtures_index.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"normal": index, "short": [s[0] for s in SHORT]}, f, ensure_ascii=False, indent=1)
    print("fixtures", len(index), "short", len(SHORT))


if __name__ == "__main__":
    main()
