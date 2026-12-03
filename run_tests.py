# -*- coding: utf-8 -*-
"""跑单测的包装器：先关掉 pytest 的第三方插件自动加载，再调 pytest。

为什么需要它（真实事故）：
  在装了 ROS2 的 Ubuntu 上（/opt/ros/jazzy），pytest 会通过 pytest11 入口点
  自动加载 launch_testing 与 launch_testing_ros_pytest_entrypoint 两个插件，
  它们会 import yaml / launch，一旦环境里缺 yaml 就整个 pytest 起不来：

      ModuleNotFoundError: No module named 'yaml'

  而 `-p no:launch_testing` 也救不了——第二个入口点仍会加载并抛
      PluginValidationError: unknown hook 'pytest_launch_collect_makemodule'

  唯一可靠的解法是关掉插件自动加载。本包不依赖任何第三方 pytest 插件，
  所以这样做没有副作用。Windows / 干净的 Linux 上行为一致。

用法：
    python run_tests.py            # 等价于 pytest tests -q
    python run_tests.py -v         # 额外参数原样透传给 pytest
"""
import os
import sys

os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"

try:
    import pytest
except ImportError:
    sys.stderr.write("pytest 未安装：python -m pip install pytest\n")
    sys.exit(2)

args = ["tests", "-q"] + sys.argv[1:]
sys.exit(pytest.main(args))
