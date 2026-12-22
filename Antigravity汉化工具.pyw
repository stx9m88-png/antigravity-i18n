#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 无黑框桌面启动器：双击直接打开 Claude 风格汉化管理界面。"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

import gui_app  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(gui_app.main())
