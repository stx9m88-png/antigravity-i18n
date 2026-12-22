# Antigravity i18n — Google Antigravity（反重力）中文汉化包与多语言管理器

<p align="center">
  <strong>面向 Google Antigravity（反重力）桌面端的非破坏性中文汉化包 / 多语言本地化管理器 · 支持简体中文 / 繁體中文 / 日本語 / 한국어</strong><br />
  Non-destructive, reversible multi-language localization manager for Google Antigravity Desktop (v2.42.0)
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-2.0.0-D97757" />
  <img alt="Target" src="https://img.shields.io/badge/Antigravity-v2.42.0-2A7B55" />
  <img alt="Languages" src="https://img.shields.io/badge/locales-zh--CN%20%7C%20zh--TW%20%7C%20ja%20%7C%20ko-5D5B55" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-blue" />
</p>

---

## 小白一键下载（推荐，免安装 Python）

直接前往 [**Releases 最新版本**](https://github.com/stx9m88-png/antigravity-i18n/releases/latest) 下载 **`Antigravity-i18n-v2.0.0-win-x64.exe`**：
1. 双击打开 `.exe`（纯原生桌面窗口，无需安装 Python，不弹浏览器、不闪黑框）。
2. 完全退出 Antigravity（含右下角系统托盘）。
3. 选择你要的语言（默认简体中文），点击 **「安装 / 切换」**，再重启 Antigravity 即可！

> 安全提示：`.exe` 会在同目录自动生成 `.agy-zh-backup/` 原版备份，随时可一键无损还原英文。首次打开若 Windows SmartScreen 弹出提示，点击「更多信息 → 仍要运行」即可（代码 100% 开源透明，也可自行从源码构建）。

---

## Supported Locales / 支持语言

| Code | Language | Scope |
| :--- | :--- | :--- |
| `zh-CN` | **简体中文** | **27,047** UI 词条 · 116 精确正则 · 原生菜单/托盘/弹窗完整覆盖 |
| `zh-TW` | **繁體中文** | **23,963** UI 詞條 · 116 精確正規 · 原生選單/系統匣/對話框完整覆蓋 |
| `ja` | **日本語** | **10,291** UI 辞書 · 23 正規表現 · ネイティブメニュー・トレイ対応 |
| `ko` | **한국어** | **10,230** UI 사전 · 23 정규식 · 기본 메뉴·트레이 지원 |
| `en` | **English** | One-click lossless restore from SHA-256 verified backup |

## Highlights / 核心特性

- **Pure Native Desktop GUI (`PyQt5`)** — Clean warm editorial interface with vector SVG icons, soft rounded cards, and single-instance protection. **Zero browser launches, zero local HTTP servers, zero temp browser profiles, zero flashing console windows.** (Gracefully falls back to built-in `tkinter` if `PyQt5` isn't installed.)
- **Zero-Subprocess Process Detection** — Uses Win32 `CreateToolhelp32Snapshot` directly on Windows.
- **Hot Toggle (`Ctrl + Alt + L`)** — Losslessly switch between localized UI and original English inside Antigravity without restarting.
- **Built-in Missing-String Collector (`Ctrl + Alt + U`)** — Scan any Antigravity page/settings tab for untranslated English UI strings, copy as JSON in one click, and import straight into the manager's Custom Dictionary (or open a PR!).
- **Context-Aware Disambiguation** — e.g. `System` renders as 「系统」 in the Settings sidebar header and 「跟随系统」 inside the Light/Dark theme selector.
- **Smart Matching** — Normalizes curly apostrophes (`’` → `'`), Unicode ellipsis (`…` → `...`), whitespace, and case for section headers; supports Shadow DOM and `data-placeholder` / `aria-description` / `data-tooltip`.
- **Safe & Reversible** — Strictly skips code blocks, Monaco/CodeMirror editors, terminals, Markdown messages, and external browsing tabs. Automatically backs up the original `app.asar` and validates SHA-256 after every write with automatic rollback.
- **Full Native Electron Layer Coverage** — Localizes `dist/menu.js` (including Windows `&` mnemonics), `dist/tray.js`, `dist/main.js` (Quit & WSL dialogs), `dist/updater.js`, `dist/computer/desktopTrayController.js`, `dist/ipcHandlers.js`, `dist/webviewBrowser.js`, `dist/webviewPopupSecurity.js`, `dist/webauthn.js`, `dist/deviceChooser.js`, `dist/remote/remoteManager.js`, and `dist/remote/sshPrompts.js`.

## Quick Start / 快速开始

### 1. GUI (Recommended)

```bash
pip install -r requirements.txt   # Optional: modern PyQt5 UI
```

- **Windows**: Double-click `Antigravity汉化中心.lnk`, `Antigravity汉化工具.pyw`, or `启动汉化工具.bat`.
- **macOS / Linux**:
  ```bash
  python3 gui_app.py
  ```

### 2. CLI (Zero dependencies)

```bash
# List available locales
python scripts/patcher.py locales

# Check current status
python scripts/patcher.py status

# Dry run
python scripts/patcher.py apply --locale zh-CN --dry-run

# Apply or switch locale (quit Antigravity first)
python scripts/patcher.py apply --locale zh-CN
python scripts/patcher.py apply --locale zh-TW
python scripts/patcher.py apply --locale ja
python scripts/patcher.py apply --locale ko

# Losslessly restore original English
python scripts/patcher.py restore
```

## Project Structure

```text
├── gui_app.py                  # Modern PyQt5 native desktop manager (+ tkinter fallback)
├── Antigravity汉化工具.pyw      # Windowless Windows launcher
├── 启动汉化工具.bat              # Pure ASCII Windows launcher
├── locales/
│   ├── registry.json           # Locale metadata & disambiguation labels
│   ├── zh-CN/                  # Simplified Chinese pack
│   ├── zh-TW/                  # Traditional Chinese pack
│   ├── ja/                     # Japanese pack
│   └── ko/                     # Korean pack
├── dict/
│   └── override.example.json   # User custom override example
├── scripts/
│   ├── asar_tool.py            # Pure Python Electron ASAR reader/writer + SHA-256 verifier
│   ├── patcher.py              # Multi-language patch manager (CLI + library)
│   ├── i18n_runtime.template.js# Isolated renderer runtime + Ctrl+Alt+L / Ctrl+Alt+U
│   └── extract_strings.py      # Maintainer tool to audit native strings in app.asar
├── optional-rules/
│   └── GEMINI.zh-CN.md         # Optional Global Rule for Chinese AI replies
├── CONTRIBUTING.md
├── requirements.txt
└── LICENSE
```

## Disclaimer

This is an unofficial community localization tool and is not affiliated with or endorsed by Google. It only modifies UI display strings inside the user's local `app.asar` and never touches authentication, licensing, sandbox, IPC, or network logic. Official Antigravity updates overwrite `app.asar`; simply re-run the manager after updating.

## Credits & Third-Party Notices

Dictionary datasets include filtered, deduplicated UI entries from two MIT-licensed community projects. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for full license texts and copyright attribution:

- [antigravity-cn-community/Antigravity-Chinese-Localization](https://github.com/antigravity-cn-community/Antigravity-Chinese-Localization) (MIT)
- [markx520/Antigravity-Chinese-Dictionary](https://github.com/markx520/Antigravity-Chinese-Dictionary) (MIT)

## License

[MIT](LICENSE)
