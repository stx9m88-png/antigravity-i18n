#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
维护辅助脚本：只读提取 Antigravity app.asar 中所有原生 Electron 菜单、托盘、
更新器与弹窗文案，并可与指定语言包对比缺失词条。

用法：
  python scripts/extract_strings.py [app.asar路径]
  python scripts/extract_strings.py --compare zh-CN [app.asar路径]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import asar_tool  # noqa: E402
import patcher  # noqa: E402

PROP_RE = re.compile(r"""(?:label|title|tooltip|message|detail)\s*:\s*(['"`])((?:\\.|(?!\1)[^\n]){2,120})\1""")
BTN_RE = re.compile(r"""buttons\s*:\s*\[([^\]]{2,160})\]""")

TARGETS = [
    "dist/menu.js",
    "dist/tray.js",
    "dist/updater.js",
    "dist/main.js",
    "dist/computer/desktopTrayController.js",
    "dist/ipcHandlers.js",
    "dist/webviewBrowser.js",
    "dist/webviewPopupSecurity.js",
    "dist/webauthn.js",
    "dist/deviceChooser.js",
    "dist/remote/remoteManager.js",
    "dist/remote/sshPrompts.js",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="提取 app.asar 中的原生 UI 文案")
    parser.add_argument("asar", nargs="?", default=None, help="app.asar 路径（默认自动探测）")
    parser.add_argument("--compare", default=None, help="与指定语言包的 native-menu.json 对比缺失项")
    args = parser.parse_args()

    asar_path = patcher.resolve_asar_path(args.asar)
    arc = asar_tool.AsarArchive.open(asar_path)
    version = patcher.read_asar_app_version(arc)
    result = {"version": version, "asar": str(asar_path), "files": {}}

    all_found = set()
    for rel in TARGETS:
        if not arc.has_file(rel):
            continue
        text = arc.read_text(rel)
        found = set()
        for m in PROP_RE.finditer(text):
            s = m.group(2).strip()
            if s:
                found.add(s)
        for m in BTN_RE.finditer(text):
            for bm in re.finditer(r"""(['"])([^'"]+)\1""", m.group(1)):
                found.add(bm.group(2).strip())
        result["files"][rel] = sorted(found)
        all_found.update(found)

    if args.compare:
        _, _, nm = patcher.load_dictionaries(args.compare, include_override=False)
        covered = set(nm.get("menuLabels", {})) | set(nm.get("updaterSteps", {})) | set(nm.get("nativeStrings", {}))
        missing = sorted(s for s in all_found if s not in covered and "${" not in s)
        result["compareLocale"] = args.compare
        result["missingCount"] = len(missing)
        result["missing"] = missing

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
