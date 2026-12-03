# 情报正文提取与句子级偏移切分（S5-INTEL-011）

`extract_article(raw_html, source) -> ExtractedArticle`：从原始 HTML 提取正文，
并把正文切成带字符偏移的句子，供核对界面做原文并排对照。

## 交付内容

| 路径 | 说明 |
|---|---|
| `intel_extract/dom.py` | 轻量 DOM：标准库 `html.parser` 建树；`script/style/nav/footer/...` 解析期即丢弃 |
| `intel_extract/extractor.py` | `extract_article()`、`split_sentences()` |
| `fixtures_html/` | 15 个虚构政策/新闻夹具（F01–F15）+ 2 个短页面（S01/S02） |
| `fixtures_expected/` | 15 份期望结果（**由 spec 直出，不调用被测提取器**） |
| `tests/` | 65 个 pytest 用例（AC1 4 + AC2 5 + AC3 5 + 回归 51） |
| `tools/gen_fixtures.py` | 夹具生成器（字面量，幂等） |
| `tools/eval_similarity.py` | AC1 评测脚本：逐条相似度与汇总 |
| `tools/mutate.py` | 变异测试（12 处，三态记录 CAUGHT/MISSED/INVALID） |
| `tools/make_zip.py` | 打包 + 变异残留闸门 + 校验和自洽检查 |
| `tools/pii_scan.py` / `selftest_pii.py` | PII 自查与检测器自测 |
| `verify.py` | 一键复跑（逐条 AC → 评测脚本 → 全量 → 数据幂等 → PII → 变异 → 闸门 → 自洽） |
| `run_tests.py` | 在装了 ROS2 的 Ubuntu 上跑 pytest 的包装器（关插件自动加载） |

## 运行

```bash
python tools/gen_fixtures.py            # 重新生成夹具与期望（幂等）
python -m pytest -v tests               # 65 passed
python verify.py                        # 全量自检（含变异与闸门自测）
python verify.py --fast                 # 跳过变异与闸门自测
python verify.py --strict               # 缺任何依赖即判 FAIL（交付方自验用）
python tools/eval_similarity.py         # 只跑 AC1 评测
python tools/mutate.py                  # 只跑变异测试
python tools/make_zip.py                # 打包到 dist/
```

在装了 ROS2 的 Ubuntu 上，用 `python3 run_tests.py` 代替 `python3 -m pytest`
（原因见 `CROSS_PLATFORM.md`）。

## 输出结构

```python
ExtractedArticle(
    title, publisher_raw, published_raw, body_text,
    attachments=[{name, url}],
    body_sentences=[{idx, start, end}],
    extraction_failed, source,
)
```

`body_sentences` 的 `start`/`end` 是 `body_text` 的字符偏移，直接切片即得原句：
`body_text[s["start"]:s["end"]]`。

## 与「本单范围」7 条逐项对应

| 工单要求 | 实现 |
|---|---|
| ① 来源选择器覆盖，否则本地算法 | `source={"title","publisher","published","body"}` 支持 `tag` / `.class` / `tag.class` / `#id`；无覆盖时走 `pick_body()` 按有效段落字符数打分 |
| ② 去导航/页脚/分享/相关推荐/打印与字号控件 | 标签级 `DROP_TAGS`（nav/footer/header/aside/form/button/script/style…）+ 类名级 `DROP_HINT`（share/related/print/fontsize/toolbar/breadcrumb…） |
| ③ 保留段落；表格转逐行 `" | "`；列表保留序号 | `_blocks_text()`：段落按行、`<tr>` 转 `" | "`、`<ol>` 加 `"n. "` 前缀 |
| ④ 输出五个字段 | `title / publisher_raw / published_raw / body_text / attachments` |
| ⑤ 不足 100 字标 `extraction_failed` | `MIN_BODY_CHARS = 100`，置位并清空 `body_sentences` |
| ⑥ 切句 + 偏移 | `split_sentences()`：句末标点 `。！？；!?;`（含连续标点与右引号/右括号）+ 换行即句界，输出 `idx/start/end` |
| ⑦ 丢弃脚本样式，不执行 JS | 解析阶段丢弃；用例断言 `SHOULD_NOT_RUN` 不出现 |

## 与 AC 的对应

| AC | 证据 |
|---|---|
| 15 夹具字符级相似度 ≥ 0.95 | `tools/eval_similarity.py`：**n=15 sim_min=1.0000 sim_avg=1.0000** |
| 偏移区间截取与句子文本一致 | 401 个句子偏移全部有效且单调；另 500 例随机文本属性测试 `bad=0` |
| 不足 100 字标记失败 | S01（10 字）/S02（9 字）均 `extraction_failed=True`；边界 99/100/101 三条定向用例 |

## 自检读数（Windows 11 / Python 3.11.7，完整日志见 `docs/verify_win.log`）

```
SUMMARY 16/16 PASS | SKIP 0（未真跑，不计入通过）
全量 65 passed；变异 MUTATION PASS CAUGHT 12 / MISSED 0 / INVALID 0
PII SELFTEST 6/6 命中 | 误报 0；全树 hits=0
```

Ubuntu 侧读数见 `docs/verify_ubuntu.log` 与 `CROSS_PLATFORM.md`。
