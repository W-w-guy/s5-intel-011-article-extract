# 跨平台验证

两套环境各从 zip **全新解压**后跑一遍 `python verify.py`，日志随包：
`docs/verify_win.log`、`docs/verify_ubuntu.log`。包内文档不写自身 zip 的哈希
（重新打包后必然自相矛盾），zip 的字节数与 sha256 见交付说明正文。

| 项 | Windows 11 | Ubuntu 24.04.5 LTS（真机 VM，含 ROS2 Jazzy） |
|---|---|---|
| Python | 3.11.7 | 3.12.3 |
| 内核 | 10.0.26100 | 7.0.0-38-generic |
| verify 结果 | **16/16 PASS** | 见 `docs/verify_ubuntu.log` |
| SKIP | 0 | 0 |
| 全量测试 | 65 passed | 65 passed |
| AC1 相似度 | n=15 sim_min=1.0000 | n=15 sim_min=1.0000 |
| AC2 句子偏移 | fixtures=15 sentences=401 | fixtures=15 sentences=401 |
| 变异 | 12/12 CAUGHT / 0 MISSED / 0 INVALID | 12/12 CAUGHT / 0 MISSED / 0 INVALID |
| 打包闸门自测 | PASS（注入 M1 后 rc=2 并点名） | PASS |

## Ubuntu 上的一个真实坑：装了 ROS2 会跑不了 pytest

在 `/opt/ros/jazzy` 存在的机器上直接 `python3 -m pytest` 会失败：

```
ModuleNotFoundError: No module named 'yaml'
PluginValidationError: unknown hook 'pytest_launch_collect_makemodule'
```

原因是 pytest 通过 `pytest11` 入口点自动加载了 `launch_testing` 与
`launch_testing_ros_pytest_entrypoint` 两个插件，`-p no:launch_testing` 也救不了
（第二个入口点仍会加载）。本包不依赖任何第三方 pytest 插件，所以 `run_tests.py`
直接设 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` 再调 pytest；`verify.py` 内部同样设了这个环境变量，
两种跑法在 Windows 与 Ubuntu 上行为一致。

## 零第三方依赖

交付的默认路径只用 Python 标准库（`html.parser` 建树、自实现正文打分、自实现切句）。
`trafilatura` / `readability` 只是可选：装了才可能走 `use_trafilatura=True` 分支，
没装不影响任何 AC。两侧验证机都没装，所以实测走的就是零依赖路径。

## 可复现性

- 17 个夹具文件与 15 份期望 JSON 全部是字面量，无随机数：`python tools/gen_fixtures.py`
  重跑后逐字节相同（verify.py 有 `[PASS] gen 幂等` 断言）。
- 属性测试用固定种子 `random.Random(20261121)`，500 例随机文本两平台一致。
- 计数类数字（`SCANNED files=`）会随目录内文件数变化，判据只看 `hits=0`。
