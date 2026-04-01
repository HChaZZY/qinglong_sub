#!/usr/bin/env python3
"""
RSS订阅更新推送 - 青龙面板定时任务入口

cron: 30 */1 * * *
new Env('RSS订阅推送')
"""

import logging
import os
import sys

# 确保项目根目录在 sys.path 中（青龙脚本目录兼容）
_script_dir = os.path.dirname(os.path.abspath(__file__))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

from rss_framework.core import RSSManager

# 日志配置：青龙面板会捕获 stdout/stderr 作为任务日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def main():
    config_path = os.environ.get("RSS_CONFIG_PATH")
    state_path = os.environ.get("RSS_STATE_PATH")

    manager = RSSManager(config_path=config_path, state_path=state_path)
    manager.run()


if __name__ == "__main__":
    main()
