# 验收说明（ACCEPTANCE）— S5-INTEL-011 情报正文提取与句子级偏移切分

三条验收标准逐条对应。每条的「实际输出原文」都是从本机与验证机上**真实运行**抄回来的，
不是概述。复核命令都在包内、都能直接跑通。

一键全量复跑（含逐条 AC、评测脚本、变异、打包闸门、PII 自查）：

```
python verify.py
```

Windows 侧实测：`SUMMARY 16/16 PASS | SKIP 0`（完整日志见 `docs/verify_win.log`）。

## 验收证据（四元组）

AC1 原文：15 个虚构夹具的正文与期望结果字符级相似度 ≥ 0.95（评测脚本输出）
判定方式：逐条算 `difflib.SequenceMatcher(None, 实现产出的 body_text, 期望 body_text).ratio()`，取 15 条的最小值判门槛。期望结果 `fixtures_expected/*.json` 由 `tools/gen_fixtures.py` 按 spec 直出、**不调用被测提取器**，所以这是「实现 vs 独立期望」的比对，不是自证自话。边界有两层：① 工单只说 ≥0.95，若实现只做到 0.96 也算通过，但那说明正文有细微偏差，所以另加一条断言「15 条必须恰好 1.0」，把「勉强达标」与「逐字一致」分开；② 用反证证明 0.95 这道门槛在本数据上真的会红——把期望正文前 6% 的字符替换掉后相似度必须掉到 0.95 以下（`test_boundary_threshold_discriminates`），否则门槛是恒真的装饰。
复核命令：python tools/eval_similarity.py ; python -m pytest -v tests/test_ac1_similarity.py
实际输出原文：AC1 n=15 sim_min=1.0000 sim_avg=1.0000 threshold=0.95 -> PASS（逐条 15 行均为 sim=1.000000，如 F01 expected_chars=703 actual_chars=703、F15 expected_chars=675 actual_chars=675）；pytest 侧 4 passed —— test_fixture_count_is_15、test_every_fixture_similarity_at_least_095、test_similarity_is_exactly_one_for_all_15、test_boundary_threshold_discriminates。门槛反证：`python tools/eval_similarity.py --min 1.01` 实测 rc=1。

AC2 原文：body_sentences 的每个偏移区间截取 body_text 后与句子文本一致（属性测试）
判定方式：把「一致」拆成三条同时成立的判据——① `body_text[start:end].strip()` 非空且 `0 <= start < end <= len(body_text)`；② 相邻句子偏移单调不减、`end` 不超过下一句的 `start`（不重叠、不乱序）；③ **所有句子区间按序覆盖 body_text 的每一个非空白字符**。第③条是必须的：只判前两条的话，一个「只切出前 10 句就返回」的实现照样全绿，因为剩余文本它根本没碰。属性测试部分用固定种子 `random.Random(20261121)` 生成 500 例随机文本（含句末标点、右引号、右括号、换行、数字），逐例检查三条判据，并额外断言「切句后按偏移拼回去」与原文在去空白后完全相等（无损）。另配两条定向用例：句末右引号必须归入前一句（不能被切成下一句开头）、换行必须是句界（列表项与表格行不得并成一句）。
复核命令：python -m pytest -v -s tests/test_ac2_offsets.py
实际输出原文：[AC2] fixtures=15 sentences=401（15 个夹具共 401 个句子，全部偏移有效）;[AC2] property n=500 bad=0（500 例随机文本 0 例异常）;5 passed —— test_offsets_valid_on_all_15_fixtures、test_coverage_is_complete、test_property_over_500_random_texts、test_trailing_quotes_belong_to_sentence、test_newline_is_sentence_boundary。回归侧原有 `test_sentences.py::test_offsets_consistent[F01..F15]` 15 条与 `test_split_is_deterministic_and_lossless` 同样全绿（合计 21 条）。

AC3 原文：正文不足 100 字的页面标记为 extraction_failed（有测试）
判定方式：如果只测「9~19 字的短页面被判失败」和「600 字以上的正常页没被判失败」，那么把门槛 100 改成 99 或 101 都不会让任何用例变红——两种数据离边界太远，等于没测边界。所以这里专门构造正文长度**恰好为 99 / 100 / 101** 的三个页面：99 字必须 `extraction_failed=True`（严格小于 100 才算不足）、100 字必须 `extraction_failed=False`（刚好 100 不算不足，这条专抓把 `<` 写成 `<=` 的变异）、101 字必须 False。另断言失败时 `body_sentences` 必须被清空（防「标记了失败却还留着句子，下游照样取用」），并配反证：15 个正常夹具一个都不许被误判为失败。
复核命令：python -m pytest -v tests/test_ac3_failed.py
实际输出原文：5 passed —— test_short_pages_marked_failed（S01 正文 10 字、S02 正文 9 字，均 extraction_failed=True 且 body_sentences==[]）、test_boundary_99_is_failed（len=99 → failed=True）、test_boundary_100_is_not_failed（len=100 → failed=False，body_sentences 至少 1 句）、test_boundary_101_is_not_failed（len=101 → failed=False）、test_all_15_normal_fixtures_not_failed（15 个正常夹具 failed 全为 False）。

## 全量与自检

全量单元测试：python -m pytest -v tests
实际输出原文：65 passed。分项 4（AC1）+ 5（AC2）+ 5（AC3）+ 30（字段与正文逐字回归）+ 21（偏移与切句回归）= 65，与全量相等，该项由 `verify.py` 断言 `[PASS] 分项之和 == 全量 65 == 65`（漏跑一个测试文件会立刻暴露）。

变异测试：python tools/mutate.py
实际输出原文：MUTATION PASS CAUGHT 12 / MISSED 0 / INVALID 0。12 处变异分别改坏：句末标点漏掉分号、正文门槛 100→99、`<` 改成 `<=`、表格分隔符 `" | "` 改成逗号、失败时不清空句表、右引号不归入前一句、空片段也收进句表、附件扩展名漏掉 .pdf、忽略来源选择器覆盖、换行不再作句界、标题块重复剔除失效、有序列表序号前缀丢失。每处都使 2~32 条用例变红。三种结局分开记（CAUGHT / MISSED / INVALID），锚点在文件里必须恰好出现 1 次，变异体写入后先 `py_compile` 编译，编译不过记 INVALID 而不算抓到——否则「锚点失效」会被误记成「抓到了」。全部变异只在临时副本做，`[PASS] 交付树全程只读（脚本会自动打印实际条数，本次为 57 个文件 sha256 未变）`。

打包闸门与闸门自测：python tools/make_zip.py --check
实际输出原文：`[PASS] 变异残留闸门：12 处变异，源树干净`；注入自测 `[PASS] 闸门自测：注入 1 处残留必须被拒  注入 M1 句末标点漏掉分号 后 rc=2 且点名 M1`。只断言「干净时放行」等于没有闸门——闸门被改成无条件放行时那种断言照样通过，所以必须注入残留看它是否真的拒绝，并且错误信息里要点名变异编号。

PII 自查：python tools/selftest_pii.py 与 python tools/pii_scan.py
实际输出原文：SELFTEST 6/6 命中 | 误报 0;SCANNED files=54  hits=0。检测器自测与全树扫描是两件事：正则写错时扫描会恒不命中，`hits=0` 就变成假绿，所以「0 命中」只有在检测器被证明有效的前提下才有意义。扫描显式跳过 `SHA256SUMS`（十六进制串可能随机命中手机号正则）与扫描器自身，并在输出里逐个打印跳过了谁。

数据幂等：python tools/gen_fixtures.py
实际输出原文：fixtures 15 short 2，重跑后 17 个夹具文件（15 份 html + 2 份短页）与 15 份期望 json **逐字节相同**，由 verify.py 断言 `[PASS] gen 幂等  17 个夹具文件重生成后逐字节相同`。

## 边界与约束

- 正文门槛：严格小于 100 字才算「不足」，恰好 100 字不算不足（`test_boundary_100_is_not_failed` 守着）。门槛常量 `MIN_BODY_CHARS=100` 在 `intel_extract/extractor.py`，改它会立刻让边界用例变红。
- 句界：句末标点集合为 `。！？；!?;`，连续标点与右引号/右括号一并归入句尾；换行即句界。偏移指向 `body_text` 原始区间，不 strip。
- 表格转逐行文本、单元格用 `" | "` 分隔；`<ol>` 列表项带 `"n. "` 序号前缀，`<ul>` 不带。
- source 选择器只支持 `tag` / `.class` / `tag.class` / `#id` 四种单段写法，不支持组合选择器（如 `div.a > p`）；需要组合时走 `pick_body()` 的本地打分算法。
- 脚本与样式在解析阶段丢弃，从不执行任何 JS；`SHOULD_NOT_RUN` 标记在夹具里存在，用例断言它不出现在输出中。
- 本包零第三方依赖：未装 trafilatura / readability 也完全可跑（本机与验证机都没装）。若环境里有 trafilatura，可通过 `use_trafilatura=True` 走外部实现（离线模式、不发网络请求），但交付的默认路径是自实现。
- 交付含 1 轮免费修订，范围限于本项目 AC 内的修正。
