#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Antigravity Desktop (Electron) 多语言本地化补丁管理器（零第三方依赖，纯 Python 3）。

支持语言：locales/registry.json 中注册的所有语言包（内置 zh-CN / zh-TW / ja / ko）。

子命令：
  locales  列出所有可用语言包
  status   查看当前 Antigravity 路径、版本、备份与本地化状态
  backup   手动备份原始 app.asar
  apply    备份（如无）并安全应用指定语言补丁（支持幂等切换语言/更新词典）
  restore  从备份无损还原原版 app.asar

安全机制：
  - 默认拒绝在 Antigravity 正在运行时替换 app.asar（除非显式传入 --force）
  - 备份时记录原版版本号与 SHA-256，防止误用旧版本备份覆盖新版本客户端
  - 严格只修改原生 UI 菜单/托盘/对话框文案及向 preload.js 尾部追加隔离 DOM 翻译层
  - 绝不触碰认证、授权、IPC 通道、沙盒与网络逻辑
  - Windows 下使用 Win32 Toolhelp32Snapshot 直接检测进程，零子进程、零黑框闪烁
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    USER_DATA_DIR = Path(sys.executable).resolve().parent
    RUNTIME_TEMPLATE_PATH = BUNDLE_DIR / "scripts" / "i18n_runtime.template.js"
else:
    BUNDLE_DIR = SCRIPT_DIR.parent
    USER_DATA_DIR = SCRIPT_DIR.parent
    RUNTIME_TEMPLATE_PATH = SCRIPT_DIR / "i18n_runtime.template.js"

ROOT_DIR = USER_DATA_DIR
LOCALES_DIR = BUNDLE_DIR / "locales"
REGISTRY_PATH = LOCALES_DIR / "registry.json"
DICT_DIR = USER_DATA_DIR / "dict"

# 注入标记（同时兼容旧版 AGY_ZH_CN 标记）
MARKER_START = "/* === AGY_I18N_PATCH_START === */"
MARKER_END = "/* === AGY_I18N_PATCH_END === */"
LEGACY_MARKER_START = "/* === AGY_ZH_CN_PATCH_START === */"
LEGACY_MARKER_END = "/* === AGY_ZH_CN_PATCH_END === */"

MENU_MARKER = "/* AGY_I18N_MENU_PATCH */"
TRAY_MARKER = "/* AGY_I18N_TRAY_PATCH */"
MAIN_MARKER = "/* AGY_I18N_MAIN_PATCH */"
UPDATER_MARKER = "/* AGY_I18N_UPDATER_PATCH */"
DESKTOP_TRAY_MARKER = "/* AGY_I18N_DESKTOP_TRAY_PATCH */"
DIALOG_MARKER = "/* AGY_I18N_DIALOG_PATCH */"

BACKUP_DIR_NAME = ".agy-zh-backup"


def default_install_candidates() -> List[Path]:
    candidates: List[Path] = []
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "")
        prog_files = os.environ.get("ProgramFiles", "")
        if local_app:
            candidates.append(Path(local_app) / "Programs" / "Antigravity")
        if prog_files:
            candidates.append(Path(prog_files) / "Antigravity")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/Antigravity.app/Contents"))
        candidates.append(Path.home() / "Applications" / "Antigravity.app/Contents")
    else:
        candidates.extend([
            Path("/opt/Antigravity"),
            Path("/usr/lib/antigravity"),
            Path.home() / ".local" / "share" / "antigravity",
        ])
    return candidates


def resolve_asar_path(custom_path: Optional[str] = None) -> Path:
    if custom_path:
        p = Path(custom_path).expanduser().resolve()
        if p.is_file() and p.name.endswith(".asar"):
            return p
        for rel in (Path("resources/app.asar"), Path("Resources/app.asar"), Path("app.asar")):
            cand = p / rel
            if cand.is_file():
                return cand
        raise FileNotFoundError(f"在指定路径未找到 app.asar：{p}")

    for base in default_install_candidates():
        for rel in (Path("resources/app.asar"), Path("Resources/app.asar")):
            cand = base / rel
            if cand.is_file():
                return cand
    raise FileNotFoundError(
        "未能自动探测到 Antigravity 安装路径，请通过 --asar 参数指定 app.asar 路径。"
    )


def _win32_is_process_running(exe_name: str) -> Optional[bool]:
    """通过 Win32 Toolhelp32Snapshot 直接检测进程，不创建任何子进程或控制台窗口。"""
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        kernel32 = ctypes.windll.kernel32
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
        if snap == INVALID_HANDLE_VALUE or not snap:
            return None
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            target = exe_name.lower()
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.lower() == target:
                    return True
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
            return False
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        return None


def is_antigravity_running() -> bool:
    try:
        if sys.platform == "win32":
            win_res = _win32_is_process_running("Antigravity.exe")
            if win_res is not None:
                return win_res
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            out = subprocess.check_output(
                ["tasklist", "/FI", "IMAGENAME eq Antigravity.exe", "/NH"],
                text=True,
                errors="ignore",
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                startupinfo=si,
            )
            return "Antigravity.exe" in out
        out = subprocess.check_output(
            ["pgrep", "-f", "Antigravity"],
            text=True,
            errors="ignore",
            stderr=subprocess.DEVNULL,
        )
        return bool(out.strip())
    except Exception:
        return False


sys.path.insert(0, str(SCRIPT_DIR))
import asar_tool  # noqa: E402


def load_registry() -> dict:
    if REGISTRY_PATH.is_file():
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return {
        "defaultLocale": "zh-CN",
        "locales": [
            {
                "code": "zh-CN",
                "nativeName": "简体中文",
                "englishName": "Simplified Chinese",
                "badge": "简",
            }
        ],
    }


def list_locales() -> List[dict]:
    return list(load_registry().get("locales", []))


def get_default_locale() -> str:
    return str(load_registry().get("defaultLocale", "zh-CN"))


def get_locale_meta(locale: str) -> dict:
    for item in list_locales():
        if item.get("code") == locale:
            return item
    return {"code": locale, "nativeName": locale, "englishName": locale, "badge": locale[:2].upper()}


def get_backup_paths(asar_path: Path, backup_dir: Optional[Path] = None) -> Tuple[Path, Path]:
    bdir = backup_dir if backup_dir else (ROOT_DIR / BACKUP_DIR_NAME)
    return bdir / f"{asar_path.stem}.orig.asar", bdir / f"{asar_path.stem}.orig.meta.json"


def read_asar_app_version(arc: asar_tool.AsarArchive) -> str:
    try:
        pkg = json.loads(arc.read_text("package.json"))
        return str(pkg.get("version", "unknown"))
    except Exception:
        return "unknown"


def detect_installed_locale(arc: asar_tool.AsarArchive) -> Optional[str]:
    try:
        preload = arc.read_text("dist/preload.js")
        if MARKER_START in preload:
            m = re.search(r'const LOCALE_CODE = "([^"]+)"', preload)
            return m.group(1) if m else "zh-CN"
        if LEGACY_MARKER_START in preload:
            return "zh-CN"
        return None
    except Exception:
        return None


def is_archive_patched(arc: asar_tool.AsarArchive) -> bool:
    return detect_installed_locale(arc) is not None


def _resolve_locale_dir(locale: str) -> Path:
    ldir = LOCALES_DIR / locale
    if ldir.is_dir():
        return ldir
    if locale == "zh-CN" and (DICT_DIR / "ui-exact.json").is_file():
        return DICT_DIR
    raise FileNotFoundError(f"未找到语言包目录：{ldir}")


def load_dictionaries(locale: Optional[str] = None, include_override: bool = True) -> Tuple[Dict[str, str], List[dict], dict]:
    loc = locale or get_default_locale()
    ldir = _resolve_locale_dir(loc)

    exact_raw = json.loads((ldir / "ui-exact.json").read_text(encoding="utf-8"))
    exact: Dict[str, str] = {}
    for section, mapping in exact_raw.items():
        if section.startswith("_") or not isinstance(mapping, dict):
            continue
        for k, v in mapping.items():
            if isinstance(k, str) and isinstance(v, str) and v:
                exact[k] = v

    patterns_raw = json.loads((ldir / "ui-patterns.json").read_text(encoding="utf-8"))
    patterns: List[dict] = list(patterns_raw.get("patterns", []))

    native_menu = json.loads((ldir / "native-menu.json").read_text(encoding="utf-8"))

    # Merge optional user override dictionary (dict/override.json)
    if include_override:
        override_path = DICT_DIR / "override.json"
        if override_path.is_file():
            override = json.loads(override_path.read_text(encoding="utf-8"))
            for k, v in override.get("exact", {}).items():
                if isinstance(k, str) and isinstance(v, str) and v:
                    exact[k] = v
            extra_patterns = override.get("patterns", [])
            if isinstance(extra_patterns, list):
                patterns = extra_patterns + patterns

    return exact, patterns, native_menu


def build_preload_injection(
    exact: Dict[str, str],
    patterns: List[dict],
    version: str,
    locale: str,
) -> str:
    template = RUNTIME_TEMPLATE_PATH.read_text(encoding="utf-8")
    meta = get_locale_meta(locale)
    payload = (
        template
        .replace("__AGY_I18N_VERSION__", json.dumps(version, ensure_ascii=False))
        .replace("__AGY_I18N_LOCALE__", json.dumps(locale, ensure_ascii=False))
        .replace("__AGY_I18N_META_JSON__", json.dumps(meta, ensure_ascii=False))
        .replace("__AGY_I18N_EXACT_JSON__", json.dumps(exact, ensure_ascii=False))
        .replace("__AGY_I18N_PATTERNS_JSON__", json.dumps(patterns, ensure_ascii=False))
    )
    return f"\n\n{MARKER_START}\n{payload}\n{MARKER_END}\n"


def strip_previous_preload_injection(content: str) -> str:
    for ms, me in ((MARKER_START, MARKER_END), (LEGACY_MARKER_START, LEGACY_MARKER_END)):
        if ms in content and me in content:
            start = content.index(ms)
            end = content.index(me) + len(me)
            content = (content[:start].rstrip() + "\n" + content[end:].lstrip()).rstrip() + "\n"
    return content


def patch_preload_js(
    content: str,
    exact: Dict[str, str],
    patterns: List[dict],
    version: str,
    locale: str,
) -> str:
    cleaned = strip_previous_preload_injection(content)
    return cleaned + build_preload_injection(exact, patterns, version, locale)


def _js_sq(text: str) -> str:
    """Safe JS single-quoted string literal."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r") + "'"


def patch_menu_js(content: str, menu_labels: Dict[str, str]) -> Tuple[str, int]:
    if MENU_MARKER in content or "/* AGY_ZH_CN_MENU_PATCH */" in content:
        return content, 0

    changed = 0
    labels_json = json.dumps(menu_labels, ensure_ascii=False)
    helper = f"""
{MENU_MARKER}
const __AGY_I18N_MENU_LABELS = {labels_json};
const __AGY_I18N_MENU_REVERSE = Object.fromEntries(Object.entries(__AGY_I18N_MENU_LABELS).map(([k, v]) => [v, k]));
function __agyI18nLocalizeLabel(label) {{
    if (typeof label !== 'string') return label;
    return __AGY_I18N_MENU_LABELS[label] || label;
}}
function __agyI18nLocalizeMenu(menu) {{
    if (!menu || !Array.isArray(menu.items)) return;
    for (const item of menu.items) {{
        if (item.label && __AGY_I18N_MENU_LABELS[item.label]) {{
            item.label = __AGY_I18N_MENU_LABELS[item.label];
        }}
        if (item.submenu) {{
            __agyI18nLocalizeMenu(item.submenu);
        }}
    }}
}}
"""
    old_find = "appMenu.items.find((item) => item.label === submenuLabel)"
    new_find = (
        "appMenu.items.find((item) => {"
        " const raw = (item.label || '').replace(/&/g, '');"
        " const loc = __AGY_I18N_MENU_LABELS[submenuLabel];"
        " return raw === submenuLabel || item.label === loc || (loc && raw === loc.replace(/\\(&.\\)|&/g, ''));"
        " })"
    )
    if old_find in content:
        content = content.replace(old_find, new_find, 1)
        changed += 1

    target_set = "    electron_1.Menu.setApplicationMenu(menu);"
    replacement_set = "    __agyI18nLocalizeMenu(menu);\n    electron_1.Menu.setApplicationMenu(menu);"
    if target_set in content:
        content = content.replace(target_set, replacement_set, 1)
        changed += 1

    old_wsl = "return { label: 'Connect to WSL', submenu };"
    new_wsl = "return { label: __agyI18nLocalizeLabel('Connect to WSL'), submenu };"
    if old_wsl in content:
        content = content.replace(old_wsl, new_wsl, 1)
        changed += 1

    old_reopen = "return { label: 'Reopen Locally', click: () => relaunchWithWslDistro('') };"
    new_reopen = "return { label: __agyI18nLocalizeLabel('Reopen Locally'), click: () => relaunchWithWslDistro('') };"
    if old_reopen in content:
        content = content.replace(old_reopen, new_reopen, 1)
        changed += 1

    old_zoom_in = "label: 'Zoom In',"
    new_zoom_in = "label: __agyI18nLocalizeLabel('Zoom In'),"
    if old_zoom_in in content:
        content = content.replace(old_zoom_in, new_zoom_in, 1)
        changed += 1

    old_update_action = "const action = updater_1.updateActions[menuItem.label];"
    new_update_action = "const action = updater_1.updateActions[menuItem.label] || updater_1.updateActions[__AGY_I18N_MENU_REVERSE[menuItem.label]];"
    if old_update_action in content:
        content = content.replace(old_update_action, new_update_action, 1)
        changed += 1

    if changed > 0:
        content = content + "\n" + helper
    return content, changed


def patch_tray_js(content: str, ns: Dict[str, str]) -> Tuple[str, int]:
    if TRAY_MARKER in content or "/* AGY_ZH_CN_TRAY_PATCH */" in content:
        return content, 0
    zero_lbl = _js_sq(ns.get("No agents running", "No agents running"))
    n_tpl = ns.get("{count} agents running", "{count} agents running").replace("`", "\\`")
    old_fn = (
        "function formatRunningAgentsLabel(count) {\n"
        "    return ((count > 0 ? `${count}` : 'No') +\n"
        "        ' agent' +\n"
        "        (count === 1 ? '' : 's') +\n"
        "        ' running');\n"
        "}"
    )
    js_tpl = "`" + n_tpl.replace("{count}", "${count}") + "`"
    new_fn = (
        f"function formatRunningAgentsLabel(count) {{ {TRAY_MARKER}\n"
        f"    return count > 0 ? {js_tpl} : {zero_lbl};\n"
        "}"
    )
    if old_fn in content:
        return content.replace(old_fn, new_fn, 1), 1
    old_fn_crlf = old_fn.replace("\n", "\r\n")
    if old_fn_crlf in content:
        return content.replace(old_fn_crlf, new_fn.replace("\n", "\r\n"), 1), 1
    return content, 0


def _apply_replacements(content: str, pairs: List[Tuple[str, str]], marker: str) -> Tuple[str, int]:
    changed = 0
    for old, new in pairs:
        if old in content and old != new:
            if changed == 0 and marker and not new.endswith(marker):
                content = content.replace(old, new, 1)
            else:
                content = content.replace(old, new)
            changed += 1
    return content, changed


def patch_main_js(content: str, ns: Dict[str, str]) -> Tuple[str, int]:
    if MAIN_MARKER in content or "/* AGY_ZH_CN_MAIN_PATCH */" in content:
        return content, 0
    t = lambda k: _js_sq(ns.get(k, k))
    open_tpl = ns.get("Open {app}", "Open {app}").replace("{app}", "${electron_1.app.getName()}").replace("`", "\\`")
    wsl_tpl = ns.get('The WSL distro "{distro}" is no longer installed.', 'The WSL distro "{distro}" is no longer installed.').replace("{distro}", "${WSL_DISTRO}").replace("`", "\\`")
    pairs = [
        ("label: 'New Window',", f"label: {t('New Window')}, {MAIN_MARKER}"),
        ("label: 'No agents running',", f"label: {t('No agents running')},"),
        ("label: `Open ${electron_1.app.getName()}`,", f"label: `{open_tpl}`,"),
        ("label: 'Quit',", f"label: {t('Quit')},"),
        ("title: 'Confirm Quit',", f"title: {t('Confirm Quit')},"),
        ("message: 'Are you sure you want to quit?',", f"message: {t('Are you sure you want to quit?')},"),
        ("detail: 'There may be agents or background tasks running.',", f"detail: {t('There may be agents or background tasks running.')},"),
        ("buttons: ['Cancel', 'Quit'],", f"buttons: [{t('Cancel')}, {t('Quit')}],"),
        ("title: 'WSL distro not found',", f"title: {t('WSL distro not found')},"),
        ("detail: 'Antigravity opened on Windows instead.',", f"detail: {t('Antigravity opened on Windows instead.')},"),
        ('`The WSL distro "${WSL_DISTRO}" is no longer installed.`', f"`{wsl_tpl}`"),
    ]
    return _apply_replacements(content, pairs, "")


def patch_updater_js(content: str, updater_steps: Dict[str, str], ns: Dict[str, str]) -> Tuple[str, int]:
    if UPDATER_MARKER in content or "/* AGY_ZH_CN_UPDATER_PATCH */" in content:
        return content, 0
    changed = 0
    mapping = [
        ('MenuUpdateStep["CheckForUpdates"] = "Check for Updates";', "Check for Updates"),
        ('MenuUpdateStep["CheckingForUpdates"] = "Checking for Updates...";', "Checking for Updates..."),
        ('MenuUpdateStep["DownloadingUpdate"] = "Downloading Update...";', "Downloading Update..."),
        ('MenuUpdateStep["RestartToUpdate"] = "Restart to Update";', "Restart to Update"),
    ]
    for line, key in mapping:
        loc = updater_steps.get(key)
        if loc and line in content:
            new_line = line.replace(f'"{key}"', json.dumps(loc, ensure_ascii=False))
            if changed == 0:
                new_line = f"{new_line} {UPDATER_MARKER}"
            content = content.replace(line, new_line, 1)
            changed += 1
    t = lambda k: _js_sq(ns.get(k, k))
    dialog_pairs = [
        ("title: 'Check for Updates',", f"title: {t('Check for Updates')},"),
        ("message: 'No updates available',", f"message: {t('No updates available')},"),
        ("buttons: ['OK'],", f"buttons: [{t('OK')}],"),
    ]
    for old, new in dialog_pairs:
        if old in content and old != new:
            content = content.replace(old, new)
            changed += 1
    return content, changed


def patch_extra_native_file(rel: str, content: str, ns: Dict[str, str]) -> Tuple[str, int]:
    if DIALOG_MARKER in content or DESKTOP_TRAY_MARKER in content or "/* AGY_ZH_CN_DESKTOP_TRAY_PATCH */" in content:
        return content, 0
    t = lambda k: _js_sq(ns.get(k, k))
    pairs_map: Dict[str, List[Tuple[str, str]]] = {
        "dist/computer/desktopTrayController.js": [
            ("label: 'Review in Hub',", f"label: {t('Review in Hub')}, {DESKTOP_TRAY_MARKER}"),
            ("label: 'Stop all desktop agents',", f"label: {t('Stop all desktop agents')},"),
        ],
        "dist/ipcHandlers.js": [
            ("message: 'Folder is on the Windows filesystem',", f"message: {t('Folder is on the Windows filesystem')}, {DIALOG_MARKER}"),
            ("title: 'Open workspace',", f"title: {t('Open workspace')},"),
            ("title: 'Open workspaces',", f"title: {t('Open workspaces')},"),
            ("title: 'Select Download Folder',", f"title: {t('Select Download Folder')},"),
        ],
        "dist/webviewBrowser.js": [
            ("title: 'Clipboard access',", f"title: {t('Clipboard access')}, {DIALOG_MARKER}"),
            ("message: `${origin} wants to read your clipboard.`,", f"message: `{ns.get('{origin} wants to read your clipboard.', '{origin} wants to read your clipboard.').replace('{origin}', '${origin}')}`,"),
            ("detail: 'Only allow clipboard access if you expect this site to paste text or data.',", f"detail: {t('Only allow clipboard access if you expect this site to paste text or data.')},"),
            ("buttons: ['Allow', 'Block'],", f"buttons: [{t('Allow')}, {t('Block')}],"),
        ],
        "dist/webviewPopupSecurity.js": [
            ("label: 'Connection info…',", f"label: {t('Connection info…')}, {DIALOG_MARKER}"),
            ("title: 'Connection info',", f"title: {t('Connection info')},"),
            ("buttons: ['OK'],", f"buttons: [{t('OK')}],"),
        ],
        "dist/webauthn.js": [
            ("title: 'Choose a Passkey',", f"title: {t('Choose a Passkey')}, {DIALOG_MARKER}"),
            ("detail: 'Select a passkey account to continue:',", f"detail: {t('Select a passkey account to continue:')},"),
            ("buttons: ['Cancel'],", f"buttons: [{t('Cancel')}],"),
        ],
        "dist/deviceChooser.js": [
            ("title: 'Connect a device',", f"title: {t('Connect a device')}, {DIALOG_MARKER}"),
            ("buttons: ['Cancel'],", f"buttons: [{t('Cancel')}],"),
        ],
        "dist/remote/remoteManager.js": [
            ("title: 'Choose an SSH config file',", f"title: {t('Choose an SSH config file')}, {DIALOG_MARKER}"),
            ("title: 'Choose another SSH config file',", f"title: {t('Choose another SSH config file')},"),
            ("buttons: ['Choose Another File…', 'Cancel'],", f"buttons: [{t('Choose Another File…')}, {t('Cancel')}],"),
            ("title: 'SSH connection failed',", f"title: {t('SSH connection failed')},"),
            ("title: 'Stop SSH server',", f"title: {t('Stop SSH server')},"),
            ("detail: 'Reconnect first, then stop its server.',", f"detail: {t('Reconnect first, then stop its server.')},"),
            ("detail: 'Agents running on this host will stop and its window will close. ' +", f"detail: {t('Agents running on this host will stop and its window will close.')} + ' ' +"),
            ("buttons: ['Stop Server', 'Cancel'],", f"buttons: [{t('Stop Server')}, {t('Cancel')}],"),
            ("title: 'Microphone access',", f"title: {t('Microphone access')},"),
            ("title: 'Sign in',", f"title: {t('Sign in')},"),
            ("buttons: ['Sign In', 'Cancel'],", f"buttons: [{t('Sign In')}, {t('Cancel')}],"),
            ("buttons: ['Take Over', 'Cancel'],", f"buttons: [{t('Take Over')}, {t('Cancel')}],"),
            ("title: 'Shared home directory',", f"title: {t('Shared home directory')},"),
        ],
        "dist/remote/sshPrompts.js": [
            ("Asked again: your last answer may not have worked.", ns.get("Asked again: your last answer may not have worked.", "Asked again: your last answer may not have worked.")),
            ("That's too long.", ns.get("That's too long.", "That's too long.")),
            (">Cancel</button>", f">{ns.get('Cancel', 'Cancel')}</button>"),
            (">Continue</button>", f">{ns.get('Continue', 'Continue')}</button>"),
        ],
    }
    pairs = pairs_map.get(rel, [])
    if not pairs:
        return content, 0
    return _apply_replacements(content, pairs, "")


def save_backup(asar_path: Path, version: str, backup_dir: Optional[Path] = None) -> Path:
    b_asar, b_meta = get_backup_paths(asar_path, backup_dir)
    b_asar.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(asar_path, b_asar)
    meta = {
        "sourcePath": str(asar_path),
        "version": version,
        "sha256": asar_tool.file_sha256(b_asar),
        "size": b_asar.stat().st_size,
        "backedUpAt": datetime.now().isoformat(timespec="seconds"),
    }
    b_meta.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return b_asar


def load_backup_meta(asar_path: Path, backup_dir: Optional[Path] = None) -> Optional[dict]:
    _, b_meta = get_backup_paths(asar_path, backup_dir)
    if not b_meta.is_file():
        return None
    try:
        return json.loads(b_meta.read_text(encoding="utf-8"))
    except Exception:
        return None


def cmd_locales(_args: argparse.Namespace) -> int:
    print("=== Available Locales ===")
    for item in list_locales():
        code = item.get("code", "")
        exact, patterns, _ = load_dictionaries(code, include_override=False)
        print(f"  {code:<6} {item.get('nativeName', ''):<8} ({item.get('englishName', '')})  — exact={len(exact)}, patterns={len(patterns)}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    asar_path = resolve_asar_path(args.asar)
    arc = asar_tool.AsarArchive.open(asar_path)
    version = read_asar_app_version(arc)
    installed_locale = detect_installed_locale(arc)
    running = is_antigravity_running()
    backup_dir = Path(args.backup_dir).resolve() if args.backup_dir else None
    b_asar, _ = get_backup_paths(asar_path, backup_dir)
    meta = load_backup_meta(asar_path, backup_dir)
    integrity_ok, integrity_err = asar_tool.verify_asar_integrity(asar_path)

    print("=== Antigravity i18n 状态 ===")
    print(f"安装文件 : {asar_path}")
    print(f"客户端版本: {version}")
    if installed_locale:
        lmeta = get_locale_meta(installed_locale)
        print(f"当前语言 : {lmeta.get('nativeName')} ({installed_locale})")
    else:
        print("当前语言 : 原版英文 (en)")
    print(f"完整性校验: {'通过' if integrity_ok else f'异常（{integrity_err}）'}")
    print(f"进程状态 : {'运行中' if running else '未运行'}")
    if b_asar.is_file() and meta:
        print(f"备份文件 : {b_asar}（版本 {meta.get('version')}，时间 {meta.get('backedUpAt')}）")
    else:
        print("备份文件 : 尚未创建")
    override_file = DICT_DIR / "override.json"
    print(f"自定义词典: {'已启用 dict/override.json' if override_file.is_file() else '未配置'}")
    return 0


def cmd_backup(args: argparse.Namespace) -> int:
    asar_path = resolve_asar_path(args.asar)
    arc = asar_tool.AsarArchive.open(asar_path)
    version = read_asar_app_version(arc)
    if is_archive_patched(arc) and not args.force:
        print("错误：当前 app.asar 已包含本地化补丁，拒绝覆盖原版备份。如需强制备份请添加 --force。", file=sys.stderr)
        return 1
    backup_dir = Path(args.backup_dir).resolve() if args.backup_dir else None
    b_asar = save_backup(asar_path, version, backup_dir)
    print(f"已备份原版（v{version}）至：{b_asar}")
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    asar_path = resolve_asar_path(args.asar)
    locale = getattr(args, "locale", None) or get_default_locale()
    lmeta = get_locale_meta(locale)
    if is_antigravity_running() and not args.force and not args.asar:
        print("错误：检测到 Antigravity 正在运行。请先完全退出 Antigravity（含系统托盘）后再运行安装。", file=sys.stderr)
        return 2

    backup_dir = Path(args.backup_dir).resolve() if args.backup_dir else None
    b_asar, _ = get_backup_paths(asar_path, backup_dir)
    live_arc = asar_tool.AsarArchive.open(asar_path)
    live_version = read_asar_app_version(live_arc)
    live_patched = is_archive_patched(live_arc)

    meta = load_backup_meta(asar_path, backup_dir)
    if not live_patched:
        if not b_asar.is_file() or not meta or meta.get("version") != live_version:
            if not args.dry_run:
                save_backup(asar_path, live_version, backup_dir)
                print(f"已自动创建原版备份（v{live_version}）：{b_asar}")
            else:
                print(f"[演练模式] 将自动创建原版备份（v{live_version}）：{b_asar}")
        source_arc = live_arc
        source_version = live_version
    else:
        if b_asar.is_file() and meta and meta.get("version") == live_version:
            print(f"检测到已打补丁，将基于纯净原版备份（v{live_version}）重新构建为 {lmeta.get('nativeName')} ({locale})。")
            source_arc = asar_tool.AsarArchive.open(b_asar)
            source_version = live_version
        else:
            print("警告：当前已打补丁且未找到同版本原版备份，将仅热更新渲染层词典。")
            source_arc = live_arc
            source_version = live_version

    exact, patterns, native_menu = load_dictionaries(locale)
    menu_labels = native_menu.get("menuLabels", {})
    updater_steps = native_menu.get("updaterSteps", {})
    native_strings = native_menu.get("nativeStrings", {})

    replacements: Dict[str, bytes] = {}
    stats: List[str] = []

    # 1. Renderer preload.js injection
    preload_src = source_arc.read_text("dist/preload.js")
    preload_new = patch_preload_js(preload_src, exact, patterns, source_version, locale)
    replacements["dist/preload.js"] = preload_new.encode("utf-8")
    stats.append(f"渲染层词典注入（{locale}：精确词条 {len(exact)} 条，动态规则 {len(patterns)} 条）")

    # 2. Native application menu dist/menu.js
    if source_arc.has_file("dist/menu.js"):
        menu_new, cnt = patch_menu_js(source_arc.read_text("dist/menu.js"), menu_labels)
        if cnt > 0:
            replacements["dist/menu.js"] = menu_new.encode("utf-8")
            stats.append(f"原生菜单（{cnt} 处锚点）")

    # 3. Tray running-agent counter dist/tray.js
    if source_arc.has_file("dist/tray.js"):
        tray_new, cnt = patch_tray_js(source_arc.read_text("dist/tray.js"), native_strings)
        if cnt > 0:
            replacements["dist/tray.js"] = tray_new.encode("utf-8")
            stats.append(f"系统托盘动态计数（{cnt} 处）")

    # 4. Main process tray & dialogs dist/main.js
    if source_arc.has_file("dist/main.js"):
        main_new, cnt = patch_main_js(source_arc.read_text("dist/main.js"), native_strings)
        if cnt > 0:
            replacements["dist/main.js"] = main_new.encode("utf-8")
            stats.append(f"主进程托盘与弹窗（{cnt} 处）")

    # 5. Updater menu & dialog dist/updater.js
    if source_arc.has_file("dist/updater.js"):
        upd_new, cnt = patch_updater_js(source_arc.read_text("dist/updater.js"), updater_steps, native_strings)
        if cnt > 0:
            replacements["dist/updater.js"] = upd_new.encode("utf-8")
            stats.append(f"更新菜单与弹窗（{cnt} 处）")

    # 6. Extra native dialogs & overlays
    extra_files = [
        ("dist/computer/desktopTrayController.js", "桌面操控托盘"),
        ("dist/ipcHandlers.js", "文件对话框"),
        ("dist/webviewBrowser.js", "剪贴板权限弹窗"),
        ("dist/webviewPopupSecurity.js", "连接安全信息弹窗"),
        ("dist/webauthn.js", "通行密钥选择弹窗"),
        ("dist/deviceChooser.js", "设备连接弹窗"),
        ("dist/remote/remoteManager.js", "SSH 远程弹窗"),
        ("dist/remote/sshPrompts.js", "SSH 认证提示"),
    ]
    extra_total = 0
    for rel, _label in extra_files:
        if source_arc.has_file(rel):
            new_txt, cnt = patch_extra_native_file(rel, source_arc.read_text(rel), native_strings)
            if cnt > 0:
                replacements[rel] = new_txt.encode("utf-8")
                extra_total += cnt
    if extra_total > 0:
        stats.append(f"扩展原生弹窗与提示（{extra_total} 处）")

    if args.dry_run:
        print(f"[演练模式] 未写入任何文件。将对 {asar_path} (v{source_version}) 应用 {lmeta.get('nativeName')} ({locale})：")
        for s in stats:
            print(f"  - {s}")
        return 0

    source_arc.write_with_replacements(asar_path, replacements)
    ok, err = asar_tool.verify_asar_integrity(asar_path)
    if not ok:
        print(f"严重错误：写入后完整性校验失败（{err}），正在尝试从备份自动恢复！", file=sys.stderr)
        if b_asar.is_file():
            shutil.copy2(b_asar, asar_path)
        return 3

    print(f"安装成功！目标：{asar_path}（v{source_version}，语言：{lmeta.get('nativeName')} / {locale}）")
    for s in stats:
        print(f"  ✓ {s}")
    print("提示：重启 Antigravity 生效；按 Ctrl+Alt+L 切换中/英，按 Ctrl+Alt+U 收集当前页漏翻文案。")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    asar_path = resolve_asar_path(args.asar)
    if is_antigravity_running() and not args.force and not args.asar:
        print("错误：检测到 Antigravity 正在运行。请先完全退出 Antigravity（含系统托盘）后再运行还原。", file=sys.stderr)
        return 2

    backup_dir = Path(args.backup_dir).resolve() if args.backup_dir else None
    b_asar, _ = get_backup_paths(asar_path, backup_dir)
    meta = load_backup_meta(asar_path, backup_dir)
    if not b_asar.is_file() or not meta:
        print("错误：未找到原版备份文件，无法自动还原。", file=sys.stderr)
        return 1

    live_arc = asar_tool.AsarArchive.open(asar_path)
    live_version = read_asar_app_version(live_arc)
    if meta.get("version") != live_version and not args.force:
        print(
            f"错误：备份版本（v{meta.get('version')}）与当前客户端版本（v{live_version}）不一致，已阻止还原。如确认强制还原请加 --force。",
            file=sys.stderr,
        )
        return 1

    if asar_tool.file_sha256(b_asar) != meta.get("sha256"):
        print("错误：备份文件 SHA-256 校验不匹配，备份可能已损坏。", file=sys.stderr)
        return 1

    tmp_path = asar_path.with_suffix(".restore.tmp")
    shutil.copy2(b_asar, tmp_path)
    tmp_path.replace(asar_path)
    print(f"已成功还原原版 Antigravity（v{live_version}）：{asar_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Antigravity Desktop 多语言本地化补丁工具")
    p.add_argument("--asar", help="手动指定 Antigravity 安装目录或 app.asar 路径")
    p.add_argument("--backup-dir", help="手动指定备份目录（默认：本工具目录下 .agy-zh-backup）")
    sub = p.add_subparsers(dest="command", required=True)

    sp_locales = sub.add_parser("locales", help="列出所有可用语言包")
    sp_locales.set_defaults(func=cmd_locales)

    sp_status = sub.add_parser("status", help="查看当前本地化与备份状态")
    sp_status.set_defaults(func=cmd_status)

    sp_backup = sub.add_parser("backup", help="备份原始 app.asar")
    sp_backup.add_argument("--force", action="store_true", help="即使当前已打补丁也强制备份")
    sp_backup.set_defaults(func=cmd_backup)

    sp_apply = sub.add_parser("apply", help="应用（或切换/更新）多语言补丁")
    sp_apply.add_argument("--locale", default=None, help="目标语言代码（如 zh-CN / zh-TW / ja / ko）")
    sp_apply.add_argument("--dry-run", action="store_true", help="仅模拟检查，不写入文件")
    sp_apply.add_argument("--force", action="store_true", help="忽略运行中检测")
    sp_apply.set_defaults(func=cmd_apply)

    sp_restore = sub.add_parser("restore", help="从备份无损还原原版")
    sp_restore.add_argument("--force", action="store_true", help="忽略运行中与版本差异检测")
    sp_restore.set_defaults(func=cmd_restore)
    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        print(f"执行失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
