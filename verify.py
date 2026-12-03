# -*- coding: utf-8 -*-
"""一键复跑：逐条 AC -> 全量 -> 数据 -> PII -> 变异 -> 打包闸门 -> 自洽。

用法：
    python verify.py            # 全量（含变异与闸门自测）
    python verify.py --fast     # 跳过变异与闸门自测
    python verify.py --strict   # 缺任何依赖即判 FAIL（交付方自验用）

退出码 0 表示全过。

★ 数测试总数不用 `-q` + 正则取 `N passed`：包内 pytest.ini 若含 addopts，
  再传 -q 就是双重静默，汇总行可能缺失，正则拿到 0 —— 报告里每条都会写
  「0 passed」，看起来像一条测试都没跑，是假证据。
  统一用 `-v` + 显式清空 addopts，再数 PASSED 行。
★ 分项之和必须等于全量：漏跑一个测试文件会立刻暴露。
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = FAIL = SKIP = 0
FAILED = []
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

BASE = [sys.executable, "-m", "pytest", "-v", "--no-header",
        "-p", "no:cacheprovider", "-o", "addopts="]

# 不属于某一条 AC、但必须一起跑的回归用例（原有 51 条：字段、表格、列表、脚本样式等）。
# 单列出来是为了让「分项之和 == 全量」这条断言成立 —— 不列就等于漏跑还看不出来。
EXTRA_FILES = [("回归", ["tests/test_extract.py", "tests/test_sentences.py"],
                "原有 51 条回归用例（字段完整性、表格/列表/脚本样式）")]

AC_FILES = [
    ("AC1", "tests/test_ac1_similarity.py",
     "15 个虚构夹具的正文与期望结果字符级相似度 >= 0.95"),
    ("AC2", "tests/test_ac2_offsets.py",
     "body_sentences 的每个偏移区间截取 body_text 后与句子文本一致"),
    ("AC3", "tests/test_ac3_failed.py",
     "正文不足 100 字的页面标记为 extraction_failed"),
]

STRICT = "--strict" in sys.argv
FAST = "--fast" in sys.argv


def rec(ok, name, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] %s%s" % (name, ("  " + detail) if detail else ""))
    else:
        FAIL += 1
        FAILED.append(name)
        print("[FAIL] %s%s" % (name, ("  " + detail) if detail else ""))


def skip(name, why):
    global SKIP
    if STRICT:
        return rec(False, name, "SKIP 但 --strict 要求必须真跑：" + why)
    SKIP += 1
    print("[SKIP] %s  %s" % (name, why))


def run(args, timeout=1800, cwd=None):
    env = dict(os.environ)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return subprocess.run(args, cwd=cwd or HERE, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout,
                          env=env, creationflags=NO_WINDOW)


def n_passed(out):
    return len(re.findall(r"\bPASSED\b", out))


def sha_tree(root):
    h = {}
    skipdirs = {"__pycache__", ".pytest_cache", "dist", ".git"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skipdirs]
        for f in filenames:
            p = os.path.join(dirpath, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            h[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return h


def main():
    total_ac = 0
    print("=" * 74)
    print("分项：逐条 AC 跑对应测试文件")
    print("=" * 74)
    for ac, path, title in AC_FILES:
        r = run(BASE + [path])
        n = n_passed(r.stdout)
        total_ac += n
        ok = r.returncode == 0 and n > 0
        rec(ok, "%s 单元测试  %d passed (%s)" % (ac, n, path))
        print("      AC 原文：%s" % title)
        if not ok:
            print(r.stdout[-800:])

    for tag, paths, title in EXTRA_FILES:
        r = run(BASE + paths)
        n = n_passed(r.stdout)
        total_ac += n
        ok = r.returncode == 0 and n > 0
        rec(ok, "%s 单元测试  %d passed (%s)" % (tag, n, "+".join(paths)))
        print("      说明：%s" % title)

    print("=" * 74)
    print("AC1 评测脚本（工单原文要求「评测脚本输出」）")
    print("=" * 74)
    r = run([sys.executable, "tools/eval_similarity.py"])
    m = re.search(r"AC1 n=(\d+) sim_min=([\d.]+) sim_avg=([\d.]+)", r.stdout)
    rec(r.returncode == 0 and bool(m) and float(m.group(2)) >= 0.95,
        "AC1 评测脚本输出", ("n=%s sim_min=%s sim_avg=%s" % m.groups()) if m else "解析失败")
    r2 = run([sys.executable, "tools/eval_similarity.py", "--min", "1.01"])
    rec(r2.returncode == 1,
        "AC1 门槛反证", "把门槛调到 1.01 必须 rc=1（实测 rc=%d）" % r2.returncode)

    print("=" * 74)
    print("全量：pytest tests/")
    print("=" * 74)
    r = run(BASE + ["tests"])
    total = n_passed(r.stdout)
    rec(r.returncode == 0 and total > 0, "全量单元测试  %d passed" % total)
    nskip = len(re.findall(r"\bskipped\b", r.stdout))
    rec(nskip == 0, "无跳过用例", "SKIPPED=%d" % nskip)
    rec(total == total_ac, "分项之和 == 全量", "%d == %d" % (total_ac, total))

    print("=" * 74)
    print("数据：夹具生成器幂等（重跑 gen 后 17 个文件逐字节不变）")
    print("=" * 74)
    before = sha_tree(HERE)
    r = run([sys.executable, "tools/gen_fixtures.py"])
    after = sha_tree(HERE)
    diff = [k for k in before if before.get(k) != after.get(k)]
    rec(r.returncode == 0 and not diff, "gen 幂等",
        "17 个夹具文件重生成后逐字节相同" if not diff else "差异：%r" % diff[:3])
    rec(len([k for k in after if k.startswith("fixtures_expected/")]) == 15,
        "期望结果 15 份",
        "fixtures_expected 计数=%d" % len([k for k in after
                                          if k.startswith("fixtures_expected/")]))

    print("=" * 74)
    print("PII：检测器自测 + 全树扫描")
    print("=" * 74)
    r = run([sys.executable, "tools/selftest_pii.py"])
    m = re.search(r"SELFTEST\s+(\d+)/(\d+) 命中 \| 误报 (\d+)", r.stdout)
    rec(bool(m) and m.group(1) == m.group(2) and m.group(3) == "0",
        "PII 检测器自测", "SELFTEST %s/%s 命中 | 误报 %s" % m.groups() if m else "解析失败")
    r = run([sys.executable, "tools/pii_scan.py"])
    m = re.search(r"SCANNED files=(\d+)\s+hits=(\d+)", r.stdout)
    rec(r.returncode == 0 and bool(m) and m.group(2) == "0",
        "全树 PII 扫描", "files=%s hits=%s" % m.groups() if m else "解析失败")

    if FAST:
        skip("变异测试", "--fast")
        skip("打包闸门自测", "--fast")
    else:
        print("=" * 74)
        print("变异：改坏每处规则，断言必须变红")
        print("=" * 74)
        print("关于本输出的读法：下面每一行 [CAUGHT] 都是【故意把规则改坏后，")
        print("测试正确地变红了】——这是它应该有的样子，不是交付件坏了。")
        print("要看的只有 MISSED（断言没咬住）与 INVALID（锚点失效）。")
        r = run([sys.executable, "tools/mutate.py"], timeout=3000)
        m = re.search(r"MUTATION (PASS|FAIL)\s+CAUGHT (\d+) / MISSED (\d+) / INVALID (\d+)",
                      r.stdout)
        rec(bool(m) and m.group(1) == "PASS" and m.group(3) == "0" and m.group(4) == "0",
            "变异测试", ("MUTATION %s CAUGHT %s / MISSED %s / INVALID %s" % m.groups())
            if m else "解析失败")

        print("=" * 74)
        print("闸门：变异残留物不得被打进包（闸门自身必须有变异自测）")
        print("=" * 74)
        r = run([sys.executable, "tools/make_zip.py", "--check"])
        rec(r.returncode == 0, "打包闸门：源树干净", "rc=0")

        tmp = tempfile.mkdtemp(prefix="_gate2189_")
        work = os.path.join(tmp, "pkg")
        shutil.copytree(HERE, work, ignore=shutil.ignore_patterns(
            "__pycache__", ".pytest_cache", "dist", ".git"))
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "mut_mod", os.path.join(HERE, "tools", "mutate.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mid, old, new = mod.MUTATIONS[0]
        tgt = os.path.join(work, mod.ENGINE.replace("/", os.sep))
        src = open(tgt, encoding="utf-8").read()
        assert old in src
        open(tgt, "w", encoding="utf-8", newline="\n").write(src.replace(old, new, 1))
        changed = open(tgt, encoding="utf-8").read() != src
        r2 = run([sys.executable, "tools/make_zip.py", "--check"], cwd=work)
        rec(changed and r2.returncode == 2 and mid.split()[0] in r2.stdout,
            "闸门自测：注入 1 处残留必须被拒",
            "注入 %s 后 rc=%d 且点名 %s" % (mid, r2.returncode, mid.split()[0]))

    print("=" * 74)
    print("SUMMARY %d/%d PASS | SKIP %d（未真跑，不计入通过）" % (PASS, PASS + FAIL, SKIP))
    if FAILED:
        print("FAILED: %r" % FAILED)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
