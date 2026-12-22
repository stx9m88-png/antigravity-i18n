# Contributing / 参与贡献

Thanks for helping localize **Google Antigravity Desktop**!
感谢你为 **Google Antigravity 桌面端** 贡献本地化词条！

## How to find missing strings / 如何收集漏翻文案

1. **In-App Collector (`Ctrl + Alt + U`)**
   - Open any page, dialog, or settings tab inside Antigravity.
   - Press **`Ctrl + Alt + U`**.
   - Click **Copy JSON** to grab all visible untranslated UI strings formatted as `{"English": ""}`.
   - Paste directly into the manager's **Custom Dictionary → Import JSON**, translate, and test immediately!

2. **Native Electron Strings (`app.asar`)**
   ```bash
   python scripts/extract_strings.py --compare zh-CN
   ```
   This lists any native menu, tray, updater, or dialog strings missing from `locales/<lang>/native-menu.json`.

## Adding a new language / 新增语言包

1. Copy `locales/ja/` to `locales/<your-locale-code>/`.
2. Translate `ui-exact.json`, `ui-patterns.json`, and `native-menu.json`.
3. Register the locale metadata in `locales/registry.json`.
4. Verify JSON validity and dry-run patching:
   ```bash
   python scripts/patcher.py locales
   python scripts/patcher.py apply --locale <your-locale-code> --dry-run
   ```
5. Open a Pull Request!

## Safety rules / 贡献规范

- Never translate code snippets, CLI flags, URLs, product identifiers, or keyboard key names (`Ctrl`, `Enter`, etc.).
- Keep `"System"` context-aware via `systemThemeLabel` / `systemSectionLabel` in `locales/registry.json`.
- Keep changes focused strictly on UI localization (no telemetry, network calls, or auth modifications).
