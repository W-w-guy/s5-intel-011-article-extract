# -*- coding: utf-8 -*-
"""变异测试：把每条规则逐处改坏，断言必须变红。

只在临时副本里做，交付树全程只读（结束时逐文件比对 sha256）。

★ 三种结局必须分开记，不能只看退出码：
    CAUGHT  出现用例级 FAILED 行（真的被抓到）
    MISSED  测试仍全绿（断言没咬住，或数据里没有该分支）
    INVALID 锚点没命中 / 变异体编译不过（变异本身失效）
  把 INVALID 记成 CAUGHT 是最危险的假绿 —— 它意味着这条规则从没被测过。
"""
from __future__ import annotations

import hashlib
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = "intel_extract/extractor.py"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

MUTATIONS = [
 [
  "M1 \u53e5\u672b\u6807\u70b9\u6f0f\u6389\u5206\u53f7",
  "SENT_END = \"\u3002\uff01\uff1f\uff1b!?;\"",
  "SENT_END = \"\u3002\uff01\uff1f!?;\""
 ],
 [
  "M2 \u6b63\u6587\u95e8\u69db 100 \u6539\u6210 99",
  "MIN_BODY_CHARS = 100",
  "MIN_BODY_CHARS = 99"
 ],
 [
  "M3 \u6b63\u6587\u95e8\u69db < \u6539\u6210 <=",
  "    if len(art.body_text) < MIN_BODY_CHARS:",
  "    if len(art.body_text) <= MIN_BODY_CHARS:"
 ],
 [
  "M4 \u8868\u683c\u5355\u5143\u683c\u5206\u9694\u7b26\u6539\u6210\u9017\u53f7",
  "            yield \" | \".join(cells)",
  "            yield \"\uff0c\".join(cells)"
 ],
 [
  "M5 \u5931\u8d25\u65f6\u4e0d\u6e05\u7a7a body_sentences",
  "        art.extraction_failed = True\n        art.body_sentences = []",
  "        art.extraction_failed = True\n        art.body_sentences = split_sentences(art.body_text)"
 ],
 [
  "M6 \u53e5\u672b\u53f3\u5f15\u53f7/\u53f3\u62ec\u53f7\u4e0d\u5f52\u5165\u524d\u4e00\u53e5",
  "            while j < n and (body_text[j] in SENT_END or body_text[j] in \"\u201d\u2019\uff09)\u300b\u300d\u300f\\\"'\"):",
  "            while j < n and body_text[j] in SENT_END:"
 ],
 [
  "M7 \u7a7a\u7247\u6bb5\u4e5f\u6536\u8fdb\u53e5\u5b50\u5217\u8868",
  "    if seg.strip():\n        out.append({\"start\": s, \"end\": e})",
  "    if True:\n        out.append({\"start\": s, \"end\": e})"
 ],
 [
  "M8 \u9644\u4ef6\u6269\u5c55\u540d\u6f0f\u6389 .pdf",
  "ATTACH_EXT = (\".pdf\", \".doc\"",
  "ATTACH_EXT = (\".doc\""
 ],
 [
  "M9 \u5ffd\u7565\u6765\u6e90\u9009\u62e9\u5668\u8986\u76d6",
  "    body_node = _source_selector(root, source.get(\"body\") or \"\") or pick_body(root)",
  "    body_node = pick_body(root)"
 ],
 [
  "M10 \u6362\u884c\u4e0d\u518d\u4f5c\u4e3a\u53e5\u754c",
  "        if ch == \"\\n\":",
  "        if ch == \"\\x00\":"
 ],
 [
  "M11 \u6807\u9898\u5757\u91cd\u590d\u5254\u9664\u6761\u4ef6\u5931\u6548",
  "                                  if re.sub(r\"\\s+\", \"\", ln) != re.sub(r\"\\s+\", \"\", art.title))",
  "                                  if True)"
 ],
 [
  "M12 \u6709\u5e8f\u5217\u8868\u5e8f\u53f7\u524d\u7f00\u4e22\u5931",
  "                    prefix = (\"%d. \" % n_li) if c.tag == \"ol\" else \"\"",
  "                    prefix = \"\""
 ]
]


def sha_tree(root):
    h = {}
    skip = {"__pycache__", ".pytest_cache", "dist", ".git"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for f in filenames:
            p = os.path.join(dirpath, f)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            h[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return h


def run(cwd, args):
    e = dict(os.environ)
    e["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800,
                       env=e, creationflags=NO_WINDOW)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    before = sha_tree(HERE)
    tmp = tempfile.mkdtemp(prefix="_mut2189_")
    work = os.path.join(tmp, "pkg")
    shutil.copytree(HERE, work, ignore=shutil.ignore_patterns(
        "__pycache__", ".pytest_cache", "dist", ".git"))
    py = sys.executable
    args = [py, "-m", "pytest", "-v", "--no-header",
            "-p", "no:cacheprovider", "-o", "addopts=", "tests"]

    rc, out = run(work, args)
    if rc != 0:
        print("[FAIL] 原件基线没跑绿，变异无意义")
        print(out[-1500:])
        return 2
    print("[PASS] 原件基线：%d passed" % len(re.findall(r"\bPASSED\b", out)))

    eng = os.path.join(work, ENGINE.replace("/", os.sep))
    orig = open(eng, encoding="utf-8").read()
    caught = missed = invalid = 0
    for name, old, new in MUTATIONS:
        if orig.count(old) != 1:
            print("[INVALID] %s  锚点在文件中出现 %d 次（必须恰好 1 次）" % (name, orig.count(old)))
            invalid += 1
            continue
        mutated = orig.replace(old, new, 1)
        open(eng, "w", encoding="utf-8", newline="\n").write(mutated)
        try:
            py_compile.compile(eng, doraise=True)
        except Exception as ex:
            print("[INVALID] %s  变异体编译失败：%s" % (name, ex))
            invalid += 1
            open(eng, "w", encoding="utf-8", newline="\n").write(orig)
            continue
        rc, out = run(work, args)
        nfail = len(re.findall(r"\bFAILED\b", out))
        if nfail > 0:
            print("[CAUGHT] %s -> 测试正确地变红了，%d 条用例失败" % (name, nfail))
            caught += 1
        elif rc != 0:
            print("[WEAK] %s -> 非零退出但无用例级 FAILED 行（rc=%d），不算抓到" % (name, rc))
            missed += 1
        else:
            print("[MISSED] %s -> 测试仍全绿，断言没咬住" % name)
            missed += 1
        open(eng, "w", encoding="utf-8", newline="\n").write(orig)

    rc, out = run(work, args)
    if rc == 0:
        print("[PASS] 还原后重新全绿")
    else:
        print("[FAIL] 还原后未恢复全绿")
        missed += 1

    after = sha_tree(HERE)
    diff = [k for k in before if before.get(k) != after.get(k)]
    if diff:
        print("[FAIL] 交付树被改动：%r" % diff[:5])
        return 3
    print("[PASS] 交付树全程只读（%d 个文件 sha256 未变）" % len(before))

    ok = (missed == 0 and invalid == 0)
    print(("MUTATION PASS  CAUGHT %d / MISSED %d / INVALID %d" if ok
           else "MUTATION FAIL  CAUGHT %d / MISSED %d / INVALID %d")
          % (caught, missed, invalid))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
