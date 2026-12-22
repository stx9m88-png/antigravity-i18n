#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Antigravity i18n Manager — Polished Native Desktop GUI (PyQt5).

Features:
- Claude / Linear inspired warm editorial design (parchment #F5F4EF, stone sidebar #EFECE3,
  crisp white rounded cards with soft shadows, terracotta #D97757 primary actions, vector SVG icons).
- Pure native desktop app: ZERO browser launch, ZERO local HTTP server, ZERO flashing console scripts.
- Multi-language packs: zh-CN / zh-TW / ja / ko + one-click restore to original English.
- Live manager UI localization (zh-CN / zh-TW / ja / ko / en).
- Built-in dictionary browser, custom override editor, and one-click JSON import from Ctrl+Alt+U collector.
- Windows named mutex single-instance guard & Win32 Toolhelp32Snapshot zero-subprocess process detection.
"""

from __future__ import annotations

import contextlib
import ctypes
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    USER_DATA_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    USER_DATA_DIR = Path(__file__).resolve().parent

ROOT_DIR = USER_DATA_DIR
SCRIPTS_DIR = BUNDLE_DIR / "scripts"
DICT_DIR = USER_DATA_DIR / "dict"
OPTIONAL_RULE_PATH = BUNDLE_DIR / "optional-rules" / "GEMINI.zh-CN.md"
APP_ICON_PATH = BUNDLE_DIR / "assets" / "app.ico"

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(SCRIPTS_DIR))
import asar_tool  # noqa: E402
import patcher  # noqa: E402

APP_TITLE = "Antigravity i18n Manager"
APP_VERSION = "2.0.0"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ---- Inline Crisp SVG Icons (stroke currentColor style) ----
def _svg_icon(path_svg: str, color: str = "#5D5B55", size: int = 18) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round">{path_svg}</svg>'
    )


ICONS = {
    "brand": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
        '<path d="M12 2.2L14.5 8.8L21.2 7.4L16.4 12L21.2 16.6L14.5 15.2L12 21.8L9.5 15.2L2.8 16.6L7.6 12L2.8 7.4L9.5 8.8L12 2.2Z" '
        'fill="#D97757"/></svg>'
    ),
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18"/><path d="M12 3a14 14 0 0 0 0 18"/>',
    "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    "spark": '<path d="M12 3l1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3L12 3z"/>',
    "folder": '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    "refresh": '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>',
    "external": '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
}


# ---- Manager UI Translations ----
UI_STRINGS: Dict[str, Dict[str, str]] = {
    "zh-CN": {
        "brandSub": "多语言本地化管理器",
        "navOverview": "概览与安装",
        "navLanguages": "语言包选择",
        "navDict": "自定义词典",
        "navGuide": "指南与贡献",
        "uiLangLabel": "界面语言",
        "statusChecking": "检测中",
        "statusPatched": "已本地化",
        "statusOriginal": "原版英文",
        "statusMissing": "未找到客户端",
        "runningTitle": "检测到 Antigravity 正在运行",
        "runningDesc": "为避免文件被锁定或白屏，建议先安全退出客户端后再安装或切换语言。",
        "btnQuitApp": "请求退出",
        "cardTarget": "目标客户端与状态",
        "cardTargetSub": "自动探测本机 Antigravity 安装目录，也可手动指定 app.asar",
        "btnBrowse": "浏览",
        "btnRefresh": "刷新",
        "kpiVersion": "客户端版本",
        "kpiLocale": "当前语言",
        "kpiIntegrity": "ASAR 完整性",
        "kpiBackup": "原版备份",
        "integrityOk": "SHA-256 通过",
        "integrityFail": "校验异常",
        "backupNone": "首次安装自动创建",
        "cardAction": "本地化操作",
        "btnApplyFmt": "安装 / 切换为 {name}",
        "btnRestore": "还原原版英文",
        "btnDryRun": "演练检查",
        "btnLaunch": "启动 Antigravity",
        "cardLog": "执行日志",
        "cardLogSub": "每次写入均校验 SHA-256，异常时自动从原版备份回滚",
        "btnClear": "清空",
        "btnCopyLog": "复制日志",
        "logReady": "就绪。纯原生桌面管理器已启动，不会拉起任何浏览器或后台脚本。",
        "langTitle": "选择目标语言包",
        "langSub": "点击任意语言卡片即可设为当前安装目标，支持随时无损切换",
        "langSelected": "当前选择",
        "langInstalled": "已安装",
        "langExactFmt": "精确词条 {e} 条 · 正则 {p} 条 · 原生菜单 {m} 项",
        "dictBuiltin": "内置词条检索",
        "dictSearchPh": "搜索英文原文或译文（双击填入右侧覆盖）...",
        "dictOverride": "自定义覆盖词典 (override.json)",
        "dictOverrideSub": "优先级高于内置语言包，支持粘贴 Ctrl+Alt+U 收集的 JSON",
        "dictEnPh": "英文原文",
        "dictZhPh": "自定义译文",
        "btnAdd": "添加",
        "btnDel": "删除选中",
        "btnImport": "从剪贴板导入 JSON",
        "btnSave": "保存",
        "btnSaveApply": "保存并应用",
        "colEn": "英文原文",
        "colLoc": "译文",
        "guideTitle": "快捷键与漏翻收集工作流",
        "guideSub": "专为 GitHub 开源与社区协作设计的无损本地化架构",
        "guideBody": (
            "1. Ctrl + Alt + L  —  在 Antigravity 窗口内随时无损热切换「已翻译语言 / 原版英文」。\n"
            "2. Ctrl + Alt + U  —  打开内置「未翻译文案收集器」，一键扫描当前页面所有漏翻英文并复制 JSON。\n"
            "3. 回到本工具「自定义词典」点击「从剪贴板导入 JSON」，填好译文后点「保存并应用」即可立即生效。\n"
            "4. 若想参与 GitHub 贡献，可将翻译后的词条补充到 locales/<语言代码>/ui-exact.json 并提交 Pull Request。\n"
            "5. 安全边界：自动跳过代码块、编辑器、终端与 Markdown 正文，且仅在本地 Hub 页面生效。"
        ),
        "ruleTitle": "可选：让 AI 回复也默认使用简体中文",
        "ruleSub": "复制下方模板到 Antigravity 的 Global Rule 即可",
        "btnCopyRule": "复制规则",
        "restoreConfirmTitle": "还原原版英文",
        "restoreConfirmMsg": "确定要将 Antigravity 无损还原为原版英文吗？",
        "toastRefreshed": "状态已刷新",
        "toastApplied": "应用成功！请重启 Antigravity 生效。",
        "toastDryOk": "演练检查通过（未写入文件）",
        "toastRestored": "已无损还原为原版英文",
        "toastFailed": "操作未完成，请查看执行日志",
        "toastSaved": "已保存 {n} 条自定义词条",
        "toastImported": "已从剪贴板导入 {n} 条词条",
        "toastImportFail": "剪贴板中没有有效的 JSON 对象",
        "toastCopied": "已复制到剪贴板",
        "toastLangSet": "已选择目标语言：{name}",
        "toastQuitted": "Antigravity 已安全退出",
        "toastQuitStill": "请先在右下角系统托盘手动退出 Antigravity",
        "enOriginalName": "原版英文 (en)",
    },
    "zh-TW": {
        "brandSub": "多語言本地化管理器",
        "navOverview": "概覽與安裝",
        "navLanguages": "語言包選擇",
        "navDict": "自訂詞典",
        "navGuide": "指南與貢獻",
        "uiLangLabel": "介面語言",
        "statusChecking": "偵測中",
        "statusPatched": "已本地化",
        "statusOriginal": "原版英文",
        "statusMissing": "找不到用戶端",
        "runningTitle": "偵測到 Antigravity 正在執行",
        "runningDesc": "為避免檔案被鎖定，建議先安全結束用戶端後再安裝或切換語言。",
        "btnQuitApp": "請求結束",
        "cardTarget": "目標用戶端與狀態",
        "cardTargetSub": "自動偵測本機 Antigravity 安裝目錄，也可手動指定 app.asar",
        "btnBrowse": "瀏覽",
        "btnRefresh": "重新整理",
        "kpiVersion": "用戶端版本",
        "kpiLocale": "目前語言",
        "kpiIntegrity": "ASAR 完整性",
        "kpiBackup": "原版備份",
        "integrityOk": "SHA-256 通過",
        "integrityFail": "校驗異常",
        "backupNone": "首次安裝自動建立",
        "cardAction": "本地化操作",
        "btnApplyFmt": "安裝 / 切換為 {name}",
        "btnRestore": "還原原版英文",
        "btnDryRun": "演練檢查",
        "btnLaunch": "啟動 Antigravity",
        "cardLog": "執行日誌",
        "cardLogSub": "每次寫入皆校驗 SHA-256，異常時自動從備份回滾",
        "btnClear": "清除",
        "btnCopyLog": "複製日誌",
        "logReady": "就緒。純原生桌面管理器已啟動，不會開啟任何瀏覽器或背景指令碼。",
        "langTitle": "選擇目標語言包",
        "langSub": "點選任意語言卡片即可設為目前安裝目標",
        "langSelected": "目前選擇",
        "langInstalled": "已安裝",
        "langExactFmt": "精確詞條 {e} 條 · 正規 {p} 條 · 原生選單 {m} 項",
        "dictBuiltin": "內建詞條搜尋",
        "dictSearchPh": "搜尋英文原文或譯文（連按兩下填入右側覆蓋）...",
        "dictOverride": "自訂覆蓋詞典 (override.json)",
        "dictOverrideSub": "優先權高於內建語言包，支援貼上 Ctrl+Alt+U 收集的 JSON",
        "dictEnPh": "英文原文",
        "dictZhPh": "自訂譯文",
        "btnAdd": "新增",
        "btnDel": "刪除選取",
        "btnImport": "從剪貼簿匯入 JSON",
        "btnSave": "儲存",
        "btnSaveApply": "儲存並套用",
        "colEn": "英文原文",
        "colLoc": "譯文",
        "guideTitle": "快捷鍵與漏翻收集工作流",
        "guideSub": "專為 GitHub 開源與社群協作設計的無損本地化架構",
        "guideBody": (
            "1. Ctrl + Alt + L  —  在 Antigravity 視窗內隨時熱切換「翻譯語言 / 原版英文」。\n"
            "2. Ctrl + Alt + U  —  開啟內建「未翻譯文案收集器」，一鍵掃描並複製 JSON。\n"
            "3. 回到「自訂詞典」點選「從剪貼簿匯入 JSON」，補完譯文後儲存並套用即可。\n"
            "4. 歡迎將翻譯補充至 locales/<語言代碼>/ui-exact.json 並提交 GitHub PR。"
        ),
        "ruleTitle": "可選：讓 AI 回覆也預設使用繁體中文",
        "ruleSub": "複製下方範本到 Antigravity 的 Global Rule 即可",
        "btnCopyRule": "複製規則",
        "restoreConfirmTitle": "還原原版英文",
        "restoreConfirmMsg": "確定要將 Antigravity 無損還原為原版英文嗎？",
        "toastRefreshed": "狀態已更新",
        "toastApplied": "套用成功！請重新啟動 Antigravity 生效。",
        "toastDryOk": "演練檢查通過",
        "toastRestored": "已無損還原為原版英文",
        "toastFailed": "操作未完成，請檢視執行日誌",
        "toastSaved": "已儲存 {n} 條自訂詞條",
        "toastImported": "已匯入 {n} 條詞條",
        "toastImportFail": "剪貼簿中沒有有效的 JSON 物件",
        "toastCopied": "已複製到剪貼簿",
        "toastLangSet": "已選擇目標語言：{name}",
        "toastQuitted": "Antigravity 已安全結束",
        "toastQuitStill": "請先在系統匣手動結束 Antigravity",
        "enOriginalName": "原版英文 (en)",
    },
    "ja": {
        "brandSub": "多言語ローカライゼーション",
        "navOverview": "概要と適用",
        "navLanguages": "言語パック",
        "navDict": "カスタム辞書",
        "navGuide": "ガイドと貢献",
        "uiLangLabel": "UI 言語",
        "statusChecking": "確認中",
        "statusPatched": "適用済み",
        "statusOriginal": "オリジナル (EN)",
        "statusMissing": "未検出",
        "runningTitle": "Antigravity が実行中です",
        "runningDesc": "ファイルロックを避けるため、適用前にアプリを終了してください。",
        "btnQuitApp": "終了をリクエスト",
        "cardTarget": "対象クライアントと状態",
        "cardTargetSub": "app.asar を自動検出するか、手動で指定してください",
        "btnBrowse": "参照",
        "btnRefresh": "更新",
        "kpiVersion": "バージョン",
        "kpiLocale": "現在の言語",
        "kpiIntegrity": "ASAR 整合性",
        "kpiBackup": "バックアップ",
        "integrityOk": "SHA-256 正常",
        "integrityFail": "検証エラー",
        "backupNone": "初回適用時に作成",
        "cardAction": "アクション",
        "btnApplyFmt": "{name} を適用 / 切替",
        "btnRestore": "英語に戻す",
        "btnDryRun": "ドライラン",
        "btnLaunch": "起動",
        "cardLog": "実行ログ",
        "cardLogSub": "書き込み後に SHA-256 を検証し、異常時は自動復元します",
        "btnClear": "クリア",
        "btnCopyLog": "コピー",
        "logReady": "準備完了。ブラウザーやバックグラウンドスクリプトは起動しません。",
        "langTitle": "言語パックを選択",
        "langSub": "適用したい言語カードを選択してください",
        "langSelected": "選択中",
        "langInstalled": "適用済み",
        "langExactFmt": "辞書 {e} 件 · 正規表現 {p} 件 · メニュー {m} 件",
        "dictBuiltin": "内蔵辞書検索",
        "dictSearchPh": "原文または訳文で検索（ダブルクリックで右へ追加）...",
        "dictOverride": "カスタム上書き辞書 (override.json)",
        "dictOverrideSub": "Ctrl+Alt+U でコピーした JSON をそのまま取り込めます",
        "dictEnPh": "英語原文",
        "dictZhPh": "訳文",
        "btnAdd": "追加",
        "btnDel": "削除",
        "btnImport": "JSON をインポート",
        "btnSave": "保存",
        "btnSaveApply": "保存して適用",
        "colEn": "英語",
        "colLoc": "訳文",
        "guideTitle": "ショートカットと未翻訳収集",
        "guideSub": "GitHub コミュニティ貢献に対応した非破壊設計",
        "guideBody": (
            "1. Ctrl + Alt + L  —  Antigravity 内で翻訳言語 / 英語を即時切替。\n"
            "2. Ctrl + Alt + U  —  現在のページの未翻訳テキストを収集し JSON をコピー。\n"
            "3. 「カスタム辞書」で JSON を取り込み、翻訳して保存・適用できます。"
        ),
        "ruleTitle": "任意：AI 応答のデフォルト言語ルール",
        "ruleSub": "Antigravity の Global Rule に貼り付けて使用できます",
        "btnCopyRule": "ルールをコピー",
        "restoreConfirmTitle": "英語に戻す",
        "restoreConfirmMsg": "Antigravity をオリジナルの英語に戻しますか？",
        "toastRefreshed": "更新しました",
        "toastApplied": "適用しました。Antigravity を再起動してください。",
        "toastDryOk": "ドライランが成功しました",
        "toastRestored": "オリジナルの英語に復元しました",
        "toastFailed": "失敗しました。ログを確認してください",
        "toastSaved": "{n} 件の辞書エントリを保存しました",
        "toastImported": "{n} 件を取り込みました",
        "toastImportFail": "クリップボードに有効な JSON がありません",
        "toastCopied": "コピーしました",
        "toastLangSet": "選択中の言語：{name}",
        "toastQuitted": "Antigravity を終了しました",
        "toastQuitStill": "トレイから手動で終了してください",
        "enOriginalName": "English (en)",
    },
    "ko": {
        "brandSub": "다국어 로컬라이제이션",
        "navOverview": "개요 및 설치",
        "navLanguages": "언어 팩",
        "navDict": "사용자 사전",
        "navGuide": "가이드 및 기여",
        "uiLangLabel": "UI 언어",
        "statusChecking": "확인 중",
        "statusPatched": "적용됨",
        "statusOriginal": "원본 (EN)",
        "statusMissing": "찾을 수 없음",
        "runningTitle": "Antigravity가 실행 중입니다",
        "runningDesc": "파일 잠금을 방지하려면 적용 전에 클라이언트를 종료하세요.",
        "btnQuitApp": "종료 요청",
        "cardTarget": "대상 클라이언트 및 상태",
        "cardTargetSub": "app.asar를 자동 감지하거나 직접 선택하세요",
        "btnBrowse": "찾아보기",
        "btnRefresh": "새로고침",
        "kpiVersion": "버전",
        "kpiLocale": "현재 언어",
        "kpiIntegrity": "ASAR 무결성",
        "kpiBackup": "원본 백업",
        "integrityOk": "SHA-256 통과",
        "integrityFail": "검증 오류",
        "backupNone": "최초 설치 시 자동 생성",
        "cardAction": "작업",
        "btnApplyFmt": "{name} 설치 / 전환",
        "btnRestore": "영어로 복원",
        "btnDryRun": "시뮬레이션",
        "btnLaunch": "실행",
        "cardLog": "실행 로그",
        "cardLogSub": "쓰기 후 SHA-256 무결성을 검증하며 오류 시 자동 복원합니다",
        "btnClear": "지우기",
        "btnCopyLog": "복사",
        "logReady": "준비 완료. 브라우저나 백그라운드 스크립트를 실행하지 않습니다.",
        "langTitle": "대상 언어 팩 선택",
        "langSub": "원하는 언어 카드를 선택해 적용하세요",
        "langSelected": "선택됨",
        "langInstalled": "설치됨",
        "langExactFmt": "사전 {e}개 · 정규식 {p}개 · 메뉴 {m}개",
        "dictBuiltin": "내장 사전 검색",
        "dictSearchPh": "원문 또는 번역으로 검색 (더블클릭하여 오른쪽에 추가)...",
        "dictOverride": "사용자 재정의 사전 (override.json)",
        "dictOverrideSub": "Ctrl+Alt+U로 복사한 JSON을 바로 가져올 수 있습니다",
        "dictEnPh": "영어 원문",
        "dictZhPh": "번역",
        "btnAdd": "추가",
        "btnDel": "삭제",
        "btnImport": "JSON 가져오기",
        "btnSave": "저장",
        "btnSaveApply": "저장 후 적용",
        "colEn": "영어",
        "colLoc": "번역",
        "guideTitle": "단축키 및 미번역 수집",
        "guideSub": "GitHub 오픈소스 협업을 위한 안전한 로컬라이제이션 구조",
        "guideBody": (
            "1. Ctrl + Alt + L  —  Antigravity 내에서 번역 언어 / 영어를 즉시 전환.\n"
            "2. Ctrl + Alt + U  —  현재 페이지의 미번역 영어 문구를 스캔하고 JSON 복사.\n"
            "3. 사용자 사전에서 JSON을 가져와 번역 후 저장·적용하세요."
        ),
        "ruleTitle": "선택 사항: AI 응답 기본 언어 규칙",
        "ruleSub": "Antigravity의 Global Rule에 복사해 사용할 수 있습니다",
        "btnCopyRule": "규칙 복사",
        "restoreConfirmTitle": "영어로 복원",
        "restoreConfirmMsg": "Antigravity를 원본 영어로 복원하시겠습니까?",
        "toastRefreshed": "새로고침 완료",
        "toastApplied": "적용 완료! Antigravity를 재시작하세요.",
        "toastDryOk": "시뮬레이션 통과",
        "toastRestored": "원본 영어로 복원되었습니다",
        "toastFailed": "작업 실패. 로그를 확인하세요",
        "toastSaved": "사용자 사전 {n}개 저장됨",
        "toastImported": "{n}개 항목을 가져왔습니다",
        "toastImportFail": "클립보드에 유효한 JSON이 없습니다",
        "toastCopied": "클립보드에 복사됨",
        "toastLangSet": "선택한 언어: {name}",
        "toastQuitted": "Antigravity가 종료되었습니다",
        "toastQuitStill": "시스템 트레이에서 수동으로 종료하세요",
        "enOriginalName": "English (en)",
    },
    "en": {
        "brandSub": "Multi-language Localization Manager",
        "navOverview": "Overview",
        "navLanguages": "Languages",
        "navDict": "Dictionary",
        "navGuide": "Guide & Contribute",
        "uiLangLabel": "UI Language",
        "statusChecking": "Checking",
        "statusPatched": "Localized",
        "statusOriginal": "Original (EN)",
        "statusMissing": "Not Found",
        "runningTitle": "Antigravity is currently running",
        "runningDesc": "Please quit Antigravity cleanly before applying or switching language packs.",
        "btnQuitApp": "Request Quit",
        "cardTarget": "Target Client & Status",
        "cardTargetSub": "Auto-detected installation path, or pick app.asar manually",
        "btnBrowse": "Browse",
        "btnRefresh": "Refresh",
        "kpiVersion": "Client Version",
        "kpiLocale": "Active Locale",
        "kpiIntegrity": "ASAR Integrity",
        "kpiBackup": "Clean Backup",
        "integrityOk": "SHA-256 Valid",
        "integrityFail": "Check Failed",
        "backupNone": "Auto on first apply",
        "cardAction": "Actions",
        "btnApplyFmt": "Apply / Switch to {name}",
        "btnRestore": "Restore English",
        "btnDryRun": "Dry Run",
        "btnLaunch": "Launch App",
        "cardLog": "Execution Log",
        "cardLogSub": "Every write verifies SHA-256 integrity and rolls back on failure",
        "btnClear": "Clear",
        "btnCopyLog": "Copy",
        "logReady": "Ready. Pure native desktop manager — no browser or background scripts.",
        "langTitle": "Choose Language Pack",
        "langSub": "Select a target locale card to install or switch seamlessly",
        "langSelected": "Selected",
        "langInstalled": "Installed",
        "langExactFmt": "{e} exact · {p} patterns · {m} menu items",
        "dictBuiltin": "Built-in Dictionary",
        "dictSearchPh": "Search source or translation (double-click to override)...",
        "dictOverride": "Custom Overrides (override.json)",
        "dictOverrideSub": "Higher priority than built-in packs. Import JSON copied with Ctrl+Alt+U.",
        "dictEnPh": "English text",
        "dictZhPh": "Translation",
        "btnAdd": "Add",
        "btnDel": "Delete Selected",
        "btnImport": "Import JSON",
        "btnSave": "Save",
        "btnSaveApply": "Save & Apply",
        "colEn": "English",
        "colLoc": "Translation",
        "guideTitle": "Shortcuts & Missing-String Collector",
        "guideSub": "Non-destructive architecture built for open-source collaboration",
        "guideBody": (
            "1. Ctrl + Alt + L  —  Losslessly toggle localized UI / original English inside Antigravity.\n"
            "2. Ctrl + Alt + U  —  Scan visible untranslated UI text on any page and copy as JSON.\n"
            "3. Paste into Custom Overrides, translate, and click Save & Apply.\n"
            "4. Contribute PRs to locales/<lang>/ui-exact.json on GitHub!"
        ),
        "ruleTitle": "Optional: Default AI Response Language Rule",
        "ruleSub": "Paste into Antigravity Global Rules if desired",
        "btnCopyRule": "Copy Rule",
        "restoreConfirmTitle": "Restore English",
        "restoreConfirmMsg": "Restore Antigravity back to original English?",
        "toastRefreshed": "Status refreshed",
        "toastApplied": "Applied! Restart Antigravity to take effect.",
        "toastDryOk": "Dry run passed (no files modified)",
        "toastRestored": "Restored to original English",
        "toastFailed": "Action failed — check log",
        "toastSaved": "Saved {n} override entries",
        "toastImported": "Imported {n} entries from clipboard",
        "toastImportFail": "No valid JSON object found in clipboard",
        "toastCopied": "Copied to clipboard",
        "toastLangSet": "Target locale: {name}",
        "toastQuitted": "Antigravity exited cleanly",
        "toastQuitStill": "Please quit Antigravity from the system tray",
        "enOriginalName": "Original (en)",
    },
}


QSS_STYLESHEET = """
* {
    font-family: "Microsoft YaHei UI", "PingFang SC", "Segoe UI", sans-serif;
    color: #1F1E1C;
}
QMainWindow, QWidget#rootShell {
    background-color: #F5F4EF;
}
QWidget#sidebar {
    background-color: #EFECE3;
    border-right: 1px solid #E2DDD0;
}
QLabel#brandTitle {
    font-size: 14px;
    font-weight: 700;
    color: #1F1E1C;
}
QLabel#brandSub {
    font-size: 11px;
    color: #6B6860;
}
QLabel#verPill {
    background-color: #E5E1D6;
    color: #5D5B55;
    border-radius: 6px;
    padding: 2px 6px;
    font-size: 10px;
    font-weight: 600;
}
QPushButton[navBtn="true"] {
    text-align: left;
    padding: 9px 12px;
    border: none;
    border-radius: 9px;
    background-color: transparent;
    color: #55534D;
    font-size: 13px;
    font-weight: 500;
}
QPushButton[navBtn="true"]:hover {
    background-color: #E7E3D8;
    color: #1F1E1C;
}
QPushButton[navBtn="true"][active="true"] {
    background-color: #FFFFFF;
    color: #1F1E1C;
    font-weight: 600;
}
QLabel {
    background-color: transparent;
    border: none;
}
QFrame#card, QFrame#cardSoft {
    background-color: #FFFFFF;
    border: 1px solid #E5E1D6;
    border-radius: 14px;
}
QFrame#cardSoft {
    background-color: #FAF9F5;
}
QFrame#kpiTile {
    background-color: #FAF9F5;
    border: 1px solid #EAE6DA;
    border-radius: 10px;
}
QFrame#runningBanner {
    background-color: #FDF3E4;
    border: 1px solid #EED09D;
    border-radius: 11px;
}
QFrame#errorBanner {
    background-color: #FCEAEA;
    border: 1px solid #EFC1C1;
    border-radius: 11px;
}
QFrame#localeCard {
    background-color: #FFFFFF;
    border: 1.5px solid #E5E1D6;
    border-radius: 13px;
}
QFrame#localeCard[selected="true"] {
    background-color: #FFF9F6;
    border: 1.5px solid #D97757;
}
QLabel#pageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #1F1E1C;
}
QLabel#cardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #1F1E1C;
}
QLabel#cardSub {
    font-size: 12px;
    color: #7D7A72;
}
QLabel#kpiLabel {
    font-size: 11px;
    color: #8A877E;
}
QLabel#kpiVal {
    font-size: 13px;
    font-weight: 700;
    color: #1F1E1C;
}
QLabel#badgeNeutral {
    background-color: #EFECE3;
    color: #5D5B55;
    border: 1px solid #DFDACD;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
}
QLabel#badgeGreen {
    background-color: #E8F5EE;
    color: #246F4C;
    border: 1px solid #C5E4D3;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
}
QLabel#badgeRed {
    background-color: #FCEAEA;
    color: #B43838;
    border: 1px solid #F0C4C4;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
}
QLabel#langBadge {
    background-color: #FBECE6;
    color: #C25E3D;
    border: 1px solid #F2D2C6;
    border-radius: 9px;
    font-size: 15px;
    font-weight: 700;
}
QLineEdit {
    background-color: #FAF9F5;
    border: 1px solid #D9D4C7;
    border-radius: 8px;
    padding: 7px 11px;
    font-size: 12.5px;
    color: #1F1E1C;
    selection-background-color: #F2D2C6;
}
QLineEdit:focus {
    background-color: #FFFFFF;
    border: 1.5px solid #D97757;
}
QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #D9D4C7;
    border-radius: 8px;
    padding: 5px 28px 5px 10px;
    font-size: 12px;
    color: #1F1E1C;
}
QComboBox:hover {
    border-color: #BFB8A8;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #6B6860;
    margin-right: 6px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #D6D0C1;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: #FBECE6;
    selection-color: #1F1E1C;
    outline: none;
}
QSplitter::handle {
    background: transparent;
    width: 10px;
}
QPushButton#btnPrimary {
    background-color: #D97757;
    color: #FFFFFF;
    border: none;
    border-radius: 9px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#btnPrimary:hover {
    background-color: #C66444;
}
QPushButton#btnPrimary:pressed {
    background-color: #B35638;
}
QPushButton#btnPrimary:disabled {
    background-color: #E2B8A9;
    color: #FAF9F5;
}
QPushButton#btnSecondary {
    background-color: #FFFFFF;
    color: #2A2825;
    border: 1px solid #D6D0C1;
    border-radius: 9px;
    padding: 8px 14px;
    font-size: 12.5px;
    font-weight: 500;
}
QPushButton#btnSecondary:hover {
    background-color: #F2EFE7;
    border-color: #C1BAA8;
}
QPushButton#btnSecondary:disabled {
    color: #A6A298;
    background-color: #F7F5F0;
    border-color: #E5E1D6;
}
QPushButton#btnWarn {
    background-color: #FFFFFF;
    color: #8A5414;
    border: 1px solid #E8C58E;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#btnWarn:hover {
    background-color: #FFF9EE;
}
QPushButton#btnGhost {
    background-color: transparent;
    color: #5D5B55;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#btnGhost:hover {
    background-color: #ECE8DD;
    color: #1F1E1C;
}
QPlainTextEdit#logBox {
    background-color: #1F1E1C;
    color: #EDEAE2;
    border: 1px solid #2D2B28;
    border-radius: 10px;
    padding: 10px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
    selection-background-color: #574A43;
}
QTableWidget {
    background-color: #FAF9F5;
    border: 1px solid #E5E1D6;
    border-radius: 9px;
    gridline-color: #ECE8DD;
    font-size: 12px;
    alternate-background-color: #F4F2EC;
}
QTableWidget::item {
    padding: 5px 8px;
}
QTableWidget::item:selected {
    background-color: #FBECE6;
    color: #1F1E1C;
}
QHeaderView::section {
    background-color: #EFECE3;
    color: #5D5B55;
    font-size: 11.5px;
    font-weight: 600;
    border: none;
    border-bottom: 1px solid #E2DDD0;
    padding: 6px 8px;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #D0CABC;
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #B4AD9D;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QLabel#toastPill {
    background-color: #1F1E1C;
    color: #F7F5F0;
    border-radius: 10px;
    padding: 8px 16px;
    font-size: 12.5px;
    font-weight: 500;
}
"""


def _acquire_single_instance() -> Optional[int]:
    if sys.platform != "win32":
        return 1
    try:
        kernel32 = ctypes.windll.kernel32
        mutex = kernel32.CreateMutexW(None, False, "Local\\AntigravityI18nManagerMutex")
        if not mutex:
            return 1
        if kernel32.GetLastError() == 183:
            try:
                user32 = ctypes.windll.user32
                hwnd = user32.FindWindowW(None, APP_TITLE)
                if hwnd:
                    user32.ShowWindow(hwnd, 9)
                    user32.SetForegroundWindow(hwnd)
            except Exception:
                pass
            kernel32.CloseHandle(mutex)
            return None
        return int(mutex)
    except Exception:
        return 1


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = CREATE_NO_WINDOW
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
    return kwargs


def resolve_executable_from_asar(asar_path: Path) -> Optional[Path]:
    if sys.platform == "win32":
        cand = asar_path.parent.parent / "Antigravity.exe"
        if cand.is_file():
            return cand
    elif sys.platform == "darwin":
        cand = asar_path.parent.parent.parent
        if cand.name.endswith(".app") and cand.exists():
            return cand
    return None


def collect_status(custom_asar: Optional[str] = None) -> Dict[str, Any]:
    running = patcher.is_antigravity_running()
    override_path = DICT_DIR / "override.json"
    locales_info: List[Dict[str, Any]] = []
    for item in patcher.list_locales():
        code = str(item.get("code", ""))
        try:
            ex, pat, nm = patcher.load_dictionaries(code, include_override=False)
            locales_info.append({
                **item,
                "exactCount": len(ex),
                "patternCount": len(pat),
                "menuCount": len(nm.get("menuLabels", {})),
            })
        except Exception:
            locales_info.append({**item, "exactCount": 0, "patternCount": 0, "menuCount": 0})

    try:
        asar_path = patcher.resolve_asar_path(custom_asar or None)
    except Exception as exc:
        return {
            "found": False,
            "error": str(exc),
            "running": running,
            "hasOverride": override_path.is_file(),
            "locales": locales_info,
        }

    arc = asar_tool.AsarArchive.open(asar_path)
    version = patcher.read_asar_app_version(arc)
    installed_locale = patcher.detect_installed_locale(arc)
    integrity_ok, integrity_err = asar_tool.verify_asar_integrity(asar_path)
    b_asar, _ = patcher.get_backup_paths(asar_path)
    meta = patcher.load_backup_meta(asar_path)
    exe_path = resolve_executable_from_asar(asar_path)

    return {
        "found": True,
        "asarPath": str(asar_path),
        "exePath": str(exe_path) if exe_path else None,
        "version": version,
        "patched": installed_locale is not None,
        "installedLocale": installed_locale,
        "integrityOk": integrity_ok,
        "integrityError": integrity_err,
        "running": running,
        "hasOverride": override_path.is_file(),
        "locales": locales_info,
        "backup": {
            "exists": b_asar.is_file() and bool(meta),
            "path": str(b_asar),
            "version": meta.get("version") if meta else None,
            "backedUpAt": meta.get("backedUpAt") if meta else None,
            "versionMatch": bool(meta and meta.get("version") == version),
        },
    }


def run_patcher_action(fn: Callable[..., int], **kwargs: Any) -> Tuple[int, str]:
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    ns = SimpleNamespace(**kwargs)
    rc = 1
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        try:
            rc = int(fn(ns))
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            rc = 1
    output = (buf_out.getvalue() + "\n" + buf_err.getvalue()).strip()
    return rc, output


def load_override_data() -> Dict[str, Any]:
    override_path = DICT_DIR / "override.json"
    if override_path.is_file():
        try:
            data = json.loads(override_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"exact": {}, "patterns": []}


def save_override_exact(exact_obj: Dict[str, str]) -> int:
    cleaned = {
        str(k).strip(): str(v).strip()
        for k, v in exact_obj.items()
        if str(k).strip() and str(v).strip()
    }
    DICT_DIR.mkdir(parents=True, exist_ok=True)
    override_path = DICT_DIR / "override.json"
    existing_patterns = load_override_data().get("patterns", [])
    payload = {
        "_meta": {"description": "Custom override dictionary managed by Antigravity i18n Manager"},
        "exact": cleaned,
        "patterns": existing_patterns if isinstance(existing_patterns, list) else [],
    }
    override_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(cleaned)


def _run_pyqt5(mutex: int) -> int:
    from PyQt5.QtCore import QByteArray, QSize, Qt, QThread, QTimer, pyqtSignal
    from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap
    from PyQt5.QtSvg import QSvgRenderer
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QComboBox,
        QFileDialog,
        QFrame,
        QGraphicsDropShadowEffect,
        QGridLayout,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QScrollArea,
        QSplitter,
        QStackedWidget,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    def render_svg_pixmap(svg_str: str, size: int = 18) -> QPixmap:
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
        renderer.render(painter)
        painter.end()
        return pm

    def make_shadow(blur: int = 18, y_off: int = 3, alpha: int = 16) -> QGraphicsDropShadowEffect:
        eff = QGraphicsDropShadowEffect()
        eff.setBlurRadius(blur)
        eff.setOffset(0, y_off)
        eff.setColor(QColor(31, 30, 28, alpha))
        return eff

    class ActionWorker(QThread):
        finished_signal = pyqtSignal(int, str, dict, str, str)

        def __init__(
            self,
            fn: Callable[[], Tuple[int, str, Dict[str, Any]]],
            ok_msg: str,
            fail_msg: str,
            parent: Optional[QWidget] = None,
        ) -> None:
            super().__init__(parent)
            self._fn = fn
            self._ok_msg = ok_msg
            self._fail_msg = fail_msg

        def run(self) -> None:
            rc, log, status = self._fn()
            self.finished_signal.emit(rc, log, status, self._ok_msg, self._fail_msg)

    class LocaleCard(QFrame):
        clicked = pyqtSignal(str)

        def __init__(self, code: str, badge: str, native_name: str, eng_name: str, desc: str) -> None:
            super().__init__()
            self.code = code
            self.setObjectName("localeCard")
            self.setCursor(Qt.PointingHandCursor)
            self.setProperty("selected", "false")
            self.setGraphicsEffect(make_shadow(14, 2, 12))

            layout = QVBoxLayout(self)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(8)

            top = QHBoxLayout()
            top.setSpacing(10)
            self.badge_lbl = QLabel(badge)
            self.badge_lbl.setObjectName("langBadge")
            self.badge_lbl.setFixedSize(36, 36)
            self.badge_lbl.setAlignment(Qt.AlignCenter)
            top.addWidget(self.badge_lbl)

            titles = QVBoxLayout()
            titles.setSpacing(1)
            self.name_lbl = QLabel(native_name)
            self.name_lbl.setStyleSheet("font-size: 14.5px; font-weight: 700; color: #1F1E1C;")
            self.sub_lbl = QLabel(f"{eng_name} · {code}")
            self.sub_lbl.setStyleSheet("font-size: 11px; color: #8A877E;")
            titles.addWidget(self.name_lbl)
            titles.addWidget(self.sub_lbl)
            top.addLayout(titles)
            top.addStretch()

            self.pill_lbl = QLabel("")
            self.pill_lbl.setStyleSheet(
                "background:#E8F5EE; color:#246F4C; border-radius:8px; padding:2px 8px; font-size:10.5px; font-weight:600;"
            )
            self.pill_lbl.hide()
            top.addWidget(self.pill_lbl)
            layout.addLayout(top)

            self.desc_lbl = QLabel(desc)
            self.desc_lbl.setWordWrap(True)
            self.desc_lbl.setStyleSheet("font-size: 12px; color: #5D5B55;")
            layout.addWidget(self.desc_lbl)

            self.stats_lbl = QLabel("")
            self.stats_lbl.setStyleSheet("font-size: 11px; color: #8A877E;")
            layout.addWidget(self.stats_lbl)

        def mousePressEvent(self, event: Any) -> None:
            if event.button() == Qt.LeftButton:
                self.clicked.emit(self.code)
            super().mousePressEvent(event)

        def set_state(self, selected: bool, installed: bool, sel_text: str, inst_text: str, stats_text: str) -> None:
            self.setProperty("selected", "true" if selected else "false")
            self.style().unpolish(self)
            self.style().polish(self)
            self.stats_lbl.setText(stats_text)
            if installed:
                self.pill_lbl.setText(inst_text)
                self.pill_lbl.setStyleSheet(
                    "background:#E8F5EE; color:#246F4C; border-radius:8px; padding:2px 8px; font-size:10.5px; font-weight:600;"
                )
                self.pill_lbl.show()
            elif selected:
                self.pill_lbl.setText(sel_text)
                self.pill_lbl.setStyleSheet(
                    "background:#FBECE6; color:#C25E3D; border-radius:8px; padding:2px 8px; font-size:10.5px; font-weight:600;"
                )
                self.pill_lbl.show()
            else:
                self.pill_lbl.hide()

    class MainWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle(APP_TITLE)
            self.resize(1040, 700)
            self.setMinimumSize(880, 580)

            self.ui_lang = patcher.get_default_locale()
            self.target_locale = patcher.get_default_locale()
            self.custom_asar: str = ""
            self.current_status: Optional[Dict[str, Any]] = None
            self.builtin_entries: List[Tuple[str, str]] = []
            self.override_exact: Dict[str, str] = {}
            self.busy = False
            self.worker: Optional[ActionWorker] = None
            self.locale_cards: Dict[str, LocaleCard] = {}

            self._set_app_icon()
            self._build_ui()
            self._apply_ui_strings()
            self._load_dicts()
            self._load_optional_rule()
            self.refresh_status()

            self._poll_timer = QTimer(self)
            self._poll_timer.timeout.connect(self._poll_running)
            self._poll_timer.start(4000)

            self._toast_timer = QTimer(self)
            self._toast_timer.setSingleShot(True)
            self._toast_timer.timeout.connect(lambda: self.toast_lbl.hide())

        def tr_ui(self, key: str, **kwargs: Any) -> str:
            table = UI_STRINGS.get(self.ui_lang, UI_STRINGS["zh-CN"])
            txt = table.get(key, UI_STRINGS["en"].get(key, key))
            return txt.format(**kwargs) if kwargs else txt

        def _set_app_icon(self) -> None:
            if APP_ICON_PATH.is_file():
                self.setWindowIcon(QIcon(str(APP_ICON_PATH)))
                return
            self.setWindowIcon(QIcon(render_svg_pixmap(ICONS["brand"], 64)))

        def _build_ui(self) -> None:
            root = QWidget()
            root.setObjectName("rootShell")
            self.setCentralWidget(root)
            main_h = QHBoxLayout(root)
            main_h.setContentsMargins(0, 0, 0, 0)
            main_h.setSpacing(0)

            # ---- Sidebar ----
            sidebar = QWidget()
            sidebar.setObjectName("sidebar")
            sidebar.setFixedWidth(224)
            sb_v = QVBoxLayout(sidebar)
            sb_v.setContentsMargins(14, 18, 14, 16)
            sb_v.setSpacing(6)

            brand_row = QHBoxLayout()
            brand_row.setSpacing(10)
            mark = QLabel()
            mark.setFixedSize(36, 36)
            mark.setAlignment(Qt.AlignCenter)
            mark.setStyleSheet("background:#FBECE6; border:1px solid #F2D2C6; border-radius:10px;")
            mark.setPixmap(render_svg_pixmap(ICONS["brand"], 22))
            brand_row.addWidget(mark)

            bt = QVBoxLayout()
            bt.setSpacing(1)
            t_top = QHBoxLayout()
            t_top.setSpacing(5)
            lbl_brand = QLabel("Antigravity")
            lbl_brand.setObjectName("brandTitle")
            lbl_ver = QLabel(f"v{APP_VERSION}")
            lbl_ver.setObjectName("verPill")
            t_top.addWidget(lbl_brand)
            t_top.addWidget(lbl_ver)
            t_top.addStretch()
            bt.addLayout(t_top)
            self.brand_sub_lbl = QLabel("")
            self.brand_sub_lbl.setObjectName("brandSub")
            bt.addWidget(self.brand_sub_lbl)
            brand_row.addLayout(bt)
            sb_v.addLayout(brand_row)
            sb_v.addSpacing(18)

            self.nav_btns: Dict[str, QPushButton] = {}
            for key, icon_key in [
                ("overview", "overview"),
                ("languages", "globe"),
                ("dict", "book"),
                ("guide", "spark"),
            ]:
                btn = QPushButton()
                btn.setProperty("navBtn", "true")
                btn.setProperty("active", "true" if key == "overview" else "false")
                btn.setIcon(QIcon(render_svg_pixmap(_svg_icon(ICONS[icon_key], "#55534D", 18), 18)))
                btn.setIconSize(QSize(17, 17))
                btn.setCursor(Qt.PointingHandCursor)
                btn.clicked.connect(lambda _=False, k=key: self._switch_page(k))
                sb_v.addWidget(btn)
                self.nav_btns[key] = btn

            sb_v.addStretch()

            # Manager UI language switcher at bottom
            sep = QFrame()
            sep.setFrameShape(QFrame.HLine)
            sep.setStyleSheet("color:#E2DDD0;")
            sb_v.addWidget(sep)
            sb_v.addSpacing(6)

            self.ui_lang_lbl = QLabel("")
            self.ui_lang_lbl.setStyleSheet("font-size: 11px; color: #7A776F; padding-left: 2px;")
            sb_v.addWidget(self.ui_lang_lbl)

            self.ui_lang_combo = QComboBox()
            for code, label in [
                ("zh-CN", "简体中文"),
                ("zh-TW", "繁體中文"),
                ("ja", "日本語"),
                ("ko", "한국어"),
                ("en", "English"),
            ]:
                self.ui_lang_combo.addItem(label, code)
            idx = self.ui_lang_combo.findData(self.ui_lang)
            if idx >= 0:
                self.ui_lang_combo.setCurrentIndex(idx)
            self.ui_lang_combo.currentIndexChanged.connect(self._on_ui_lang_changed)
            sb_v.addWidget(self.ui_lang_combo)

            main_h.addWidget(sidebar)

            # ---- Main Content Stack ----
            content_wrap = QWidget()
            cw_v = QVBoxLayout(content_wrap)
            cw_v.setContentsMargins(26, 22, 26, 18)
            cw_v.setSpacing(12)

            self.stack = QStackedWidget()
            self.page_overview = self._build_overview_page()
            self.page_languages = self._build_languages_page()
            self.page_dict = self._build_dict_page()
            self.page_guide = self._build_guide_page()
            self.stack.addWidget(self.page_overview)
            self.stack.addWidget(self.page_languages)
            self.stack.addWidget(self.page_dict)
            self.stack.addWidget(self.page_guide)
            cw_v.addWidget(self.stack, 1)

            main_h.addWidget(content_wrap, 1)

            # Floating toast pill (child of central widget)
            self.toast_lbl = QLabel("", self)
            self.toast_lbl.setObjectName("toastPill")
            self.toast_lbl.setGraphicsEffect(make_shadow(20, 4, 48))
            self.toast_lbl.hide()

        def _build_overview_page(self) -> QWidget:
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(13)

            # Header row
            hdr = QHBoxLayout()
            self.ov_title_lbl = QLabel("")
            self.ov_title_lbl.setObjectName("pageTitle")
            hdr.addWidget(self.ov_title_lbl)
            hdr.addStretch()
            self.status_badge = QLabel("")
            self.status_badge.setObjectName("badgeNeutral")
            hdr.addWidget(self.status_badge)
            v.addLayout(hdr)

            # Running banner
            self.running_banner = QFrame()
            self.running_banner.setObjectName("runningBanner")
            rb_h = QHBoxLayout(self.running_banner)
            rb_h.setContentsMargins(14, 10, 14, 10)
            rb_v = QVBoxLayout()
            rb_v.setSpacing(2)
            self.run_title_lbl = QLabel("")
            self.run_title_lbl.setStyleSheet("font-size:12.5px; font-weight:700; color:#7F4B0F;")
            self.run_desc_lbl = QLabel("")
            self.run_desc_lbl.setStyleSheet("font-size:11.5px; color:#8A5A20;")
            rb_v.addWidget(self.run_title_lbl)
            rb_v.addWidget(self.run_desc_lbl)
            rb_h.addLayout(rb_v)
            rb_h.addStretch()
            self.btn_quit_app = QPushButton("")
            self.btn_quit_app.setObjectName("btnWarn")
            self.btn_quit_app.setCursor(Qt.PointingHandCursor)
            self.btn_quit_app.clicked.connect(self._on_close_app)
            rb_h.addWidget(self.btn_quit_app)
            self.running_banner.hide()
            v.addWidget(self.running_banner)

            # Error banner
            self.error_banner = QFrame()
            self.error_banner.setObjectName("errorBanner")
            eb_h = QHBoxLayout(self.error_banner)
            eb_h.setContentsMargins(14, 10, 14, 10)
            self.err_lbl = QLabel("")
            self.err_lbl.setWordWrap(True)
            self.err_lbl.setStyleSheet("font-size:12px; color:#942C2C;")
            eb_h.addWidget(self.err_lbl)
            self.error_banner.hide()
            v.addWidget(self.error_banner)

            # Status Card
            sc = QFrame()
            sc.setObjectName("card")
            sc.setGraphicsEffect(make_shadow(18, 3, 14))
            sc_v = QVBoxLayout(sc)
            sc_v.setContentsMargins(18, 16, 18, 16)
            sc_v.setSpacing(10)

            self.card_target_lbl = QLabel("")
            self.card_target_lbl.setObjectName("cardTitle")
            self.card_target_sub_lbl = QLabel("")
            self.card_target_sub_lbl.setObjectName("cardSub")
            sc_v.addWidget(self.card_target_lbl)
            sc_v.addWidget(self.card_target_sub_lbl)

            path_row = QHBoxLayout()
            path_row.setSpacing(8)
            self.path_edit = QLineEdit()
            self.path_edit.setPlaceholderText("app.asar")
            self.path_edit.setStyleSheet('font-family: "Cascadia Code", "Consolas", monospace; font-size: 12px;')
            path_row.addWidget(self.path_edit, 1)

            self.btn_browse = QPushButton("")
            self.btn_browse.setObjectName("btnSecondary")
            self.btn_browse.setIcon(QIcon(render_svg_pixmap(_svg_icon(ICONS["folder"], "#2A2825", 15), 15)))
            self.btn_browse.setCursor(Qt.PointingHandCursor)
            self.btn_browse.clicked.connect(self._on_browse)
            path_row.addWidget(self.btn_browse)

            self.btn_refresh = QPushButton("")
            self.btn_refresh.setObjectName("btnSecondary")
            self.btn_refresh.setIcon(QIcon(render_svg_pixmap(_svg_icon(ICONS["refresh"], "#2A2825", 15), 15)))
            self.btn_refresh.setCursor(Qt.PointingHandCursor)
            self.btn_refresh.clicked.connect(lambda: self.refresh_status(toast=True))
            path_row.addWidget(self.btn_refresh)
            sc_v.addLayout(path_row)

            # KPI row
            kpi_h = QHBoxLayout()
            kpi_h.setSpacing(10)
            self.kpi_titles: Dict[str, QLabel] = {}
            self.kpi_vals: Dict[str, QLabel] = {}
            for key in ("version", "locale", "integrity", "backup"):
                tile = QFrame()
                tile.setObjectName("kpiTile")
                tv = QVBoxLayout(tile)
                tv.setContentsMargins(12, 10, 12, 10)
                tv.setSpacing(4)
                tl = QLabel("")
                tl.setObjectName("kpiLabel")
                val = QLabel("—")
                val.setObjectName("kpiVal")
                tv.addWidget(tl)
                tv.addWidget(val)
                kpi_h.addWidget(tile, 1)
                self.kpi_titles[key] = tl
                self.kpi_vals[key] = val
            sc_v.addLayout(kpi_h)
            v.addWidget(sc)

            # Actions Card
            ac = QFrame()
            ac.setObjectName("cardSoft")
            ac.setGraphicsEffect(make_shadow(14, 2, 10))
            ac_v = QVBoxLayout(ac)
            ac_v.setContentsMargins(18, 15, 18, 15)
            ac_v.setSpacing(10)

            ah = QHBoxLayout()
            self.card_action_lbl = QLabel("")
            self.card_action_lbl.setObjectName("cardTitle")
            ah.addWidget(self.card_action_lbl)
            ah.addStretch()
            self.action_summary_lbl = QLabel("")
            self.action_summary_lbl.setObjectName("cardSub")
            ah.addWidget(self.action_summary_lbl)
            ac_v.addLayout(ah)

            br = QHBoxLayout()
            br.setSpacing(8)
            self.btn_apply = QPushButton("")
            self.btn_apply.setObjectName("btnPrimary")
            self.btn_apply.setCursor(Qt.PointingHandCursor)
            self.btn_apply.clicked.connect(lambda: self._on_apply(False))
            br.addWidget(self.btn_apply)

            self.btn_restore = QPushButton("")
            self.btn_restore.setObjectName("btnSecondary")
            self.btn_restore.setCursor(Qt.PointingHandCursor)
            self.btn_restore.clicked.connect(self._on_restore)
            br.addWidget(self.btn_restore)

            self.btn_dry_run = QPushButton("")
            self.btn_dry_run.setObjectName("btnSecondary")
            self.btn_dry_run.setCursor(Qt.PointingHandCursor)
            self.btn_dry_run.clicked.connect(lambda: self._on_apply(True))
            br.addWidget(self.btn_dry_run)

            br.addStretch()
            self.btn_launch = QPushButton("")
            self.btn_launch.setObjectName("btnGhost")
            self.btn_launch.setIcon(QIcon(render_svg_pixmap(_svg_icon(ICONS["external"], "#5D5B55", 14), 14)))
            self.btn_launch.setCursor(Qt.PointingHandCursor)
            self.btn_launch.clicked.connect(self._on_launch_app)
            br.addWidget(self.btn_launch)
            ac_v.addLayout(br)
            v.addWidget(ac)

            # Log Card
            lc = QFrame()
            lc.setObjectName("card")
            lc.setGraphicsEffect(make_shadow(14, 2, 10))
            lc_v = QVBoxLayout(lc)
            lc_v.setContentsMargins(18, 14, 18, 14)
            lc_v.setSpacing(8)

            lh = QHBoxLayout()
            self.card_log_lbl = QLabel("")
            self.card_log_lbl.setObjectName("cardTitle")
            self.card_log_sub_lbl = QLabel("")
            self.card_log_sub_lbl.setObjectName("cardSub")
            lh.addWidget(self.card_log_lbl)
            lh.addSpacing(6)
            lh.addWidget(self.card_log_sub_lbl)
            lh.addStretch()
            self.btn_copy_log = QPushButton("")
            self.btn_copy_log.setObjectName("btnGhost")
            self.btn_copy_log.setCursor(Qt.PointingHandCursor)
            self.btn_copy_log.clicked.connect(self._on_copy_log)
            lh.addWidget(self.btn_copy_log)
            self.btn_clear_log = QPushButton("")
            self.btn_clear_log.setObjectName("btnGhost")
            self.btn_clear_log.setCursor(Qt.PointingHandCursor)
            self.btn_clear_log.clicked.connect(lambda: self.log_box.clear())
            lh.addWidget(self.btn_clear_log)
            lc_v.addLayout(lh)

            self.log_box = QPlainTextEdit()
            self.log_box.setObjectName("logBox")
            self.log_box.setReadOnly(True)
            self.log_box.setMinimumHeight(140)
            lc_v.addWidget(self.log_box, 1)
            v.addWidget(lc, 1)
            return page

        def _build_languages_page(self) -> QWidget:
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(12)

            self.lang_title_lbl = QLabel("")
            self.lang_title_lbl.setObjectName("pageTitle")
            self.lang_sub_lbl = QLabel("")
            self.lang_sub_lbl.setObjectName("cardSub")
            v.addWidget(self.lang_title_lbl)
            v.addWidget(self.lang_sub_lbl)

            grid_wrap = QWidget()
            grid = QGridLayout(grid_wrap)
            grid.setContentsMargins(0, 4, 0, 0)
            grid.setSpacing(14)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)

            for idx, item in enumerate(patcher.list_locales()):
                code = str(item.get("code", ""))
                card = LocaleCard(
                    code=code,
                    badge=str(item.get("badge", code[:2].upper())),
                    native_name=str(item.get("nativeName", code)),
                    eng_name=str(item.get("englishName", code)),
                    desc=str(item.get("description", "")),
                )
                card.clicked.connect(self._on_select_locale)
                self.locale_cards[code] = card
                grid.addWidget(card, idx // 2, idx % 2)

            v.addWidget(grid_wrap)
            v.addStretch()
            return page

        def _build_dict_page(self) -> QWidget:
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(12)

            self.dict_page_title = QLabel("")
            self.dict_page_title.setObjectName("pageTitle")
            v.addWidget(self.dict_page_title)

            splitter = QSplitter(Qt.Horizontal)
            splitter.setChildrenCollapsible(False)

            # Left: built-in
            left_card = QFrame()
            left_card.setObjectName("card")
            left_v = QVBoxLayout(left_card)
            left_v.setContentsMargins(14, 14, 14, 14)
            left_v.setSpacing(8)
            self.dict_builtin_lbl = QLabel("")
            self.dict_builtin_lbl.setObjectName("cardTitle")
            left_v.addWidget(self.dict_builtin_lbl)
            self.search_edit = QLineEdit()
            self.search_edit.textChanged.connect(self._render_builtin_table)
            left_v.addWidget(self.search_edit)

            self.builtin_table = QTableWidget(0, 2)
            self.builtin_table.setAlternatingRowColors(True)
            self.builtin_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.builtin_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.builtin_table.verticalHeader().setVisible(False)
            self.builtin_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            self.builtin_table.cellDoubleClicked.connect(self._on_pick_builtin)
            left_v.addWidget(self.builtin_table, 1)
            splitter.addWidget(left_card)

            # Right: overrides
            right_card = QFrame()
            right_card.setObjectName("card")
            right_v = QVBoxLayout(right_card)
            right_v.setContentsMargins(14, 14, 14, 14)
            right_v.setSpacing(8)
            self.dict_ov_lbl = QLabel("")
            self.dict_ov_lbl.setObjectName("cardTitle")
            self.dict_ov_sub_lbl = QLabel("")
            self.dict_ov_sub_lbl.setObjectName("cardSub")
            self.dict_ov_sub_lbl.setWordWrap(True)
            right_v.addWidget(self.dict_ov_lbl)
            right_v.addWidget(self.dict_ov_sub_lbl)

            add_h = QHBoxLayout()
            add_h.setSpacing(6)
            self.ov_en_edit = QLineEdit()
            self.ov_loc_edit = QLineEdit()
            self.btn_ov_add = QPushButton("")
            self.btn_ov_add.setObjectName("btnSecondary")
            self.btn_ov_add.setCursor(Qt.PointingHandCursor)
            self.btn_ov_add.clicked.connect(self._on_ov_add)
            add_h.addWidget(self.ov_en_edit, 1)
            add_h.addWidget(self.ov_loc_edit, 1)
            add_h.addWidget(self.btn_ov_add)
            right_v.addLayout(add_h)

            self.ov_table = QTableWidget(0, 2)
            self.ov_table.setAlternatingRowColors(True)
            self.ov_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.ov_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.ov_table.verticalHeader().setVisible(False)
            self.ov_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            right_v.addWidget(self.ov_table, 1)

            btn_h = QHBoxLayout()
            btn_h.setSpacing(6)
            self.btn_ov_del = QPushButton("")
            self.btn_ov_del.setObjectName("btnGhost")
            self.btn_ov_del.setCursor(Qt.PointingHandCursor)
            self.btn_ov_del.clicked.connect(self._on_ov_delete)
            self.btn_ov_import = QPushButton("")
            self.btn_ov_import.setObjectName("btnSecondary")
            self.btn_ov_import.setCursor(Qt.PointingHandCursor)
            self.btn_ov_import.clicked.connect(self._on_ov_import)
            self.btn_ov_save = QPushButton("")
            self.btn_ov_save.setObjectName("btnSecondary")
            self.btn_ov_save.setCursor(Qt.PointingHandCursor)
            self.btn_ov_save.clicked.connect(lambda: self._on_ov_save(False))
            self.btn_ov_save_apply = QPushButton("")
            self.btn_ov_save_apply.setObjectName("btnPrimary")
            self.btn_ov_save_apply.setCursor(Qt.PointingHandCursor)
            self.btn_ov_save_apply.clicked.connect(lambda: self._on_ov_save(True))
            btn_h.addWidget(self.btn_ov_del)
            btn_h.addStretch()
            btn_h.addWidget(self.btn_ov_import)
            btn_h.addWidget(self.btn_ov_save)
            btn_h.addWidget(self.btn_ov_save_apply)
            right_v.addLayout(btn_h)
            splitter.addWidget(right_card)
            splitter.setSizes([350, 430])

            v.addWidget(splitter, 1)
            return page

        def _build_guide_page(self) -> QWidget:
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(13)

            self.guide_page_title = QLabel("")
            self.guide_page_title.setObjectName("pageTitle")
            v.addWidget(self.guide_page_title)

            gc = QFrame()
            gc.setObjectName("card")
            gc.setGraphicsEffect(make_shadow(16, 2, 12))
            gv = QVBoxLayout(gc)
            gv.setContentsMargins(18, 16, 18, 16)
            gv.setSpacing(8)
            self.guide_title_lbl = QLabel("")
            self.guide_title_lbl.setObjectName("cardTitle")
            self.guide_sub_lbl = QLabel("")
            self.guide_sub_lbl.setObjectName("cardSub")
            self.guide_body_lbl = QLabel("")
            self.guide_body_lbl.setWordWrap(True)
            self.guide_body_lbl.setStyleSheet("font-size: 13px; color: #3D3B36; line-height: 1.65;")
            gv.addWidget(self.guide_title_lbl)
            gv.addWidget(self.guide_sub_lbl)
            gv.addSpacing(4)
            gv.addWidget(self.guide_body_lbl)
            v.addWidget(gc)

            rc = QFrame()
            rc.setObjectName("cardSoft")
            rc.setGraphicsEffect(make_shadow(14, 2, 10))
            rv = QVBoxLayout(rc)
            rv.setContentsMargins(18, 16, 18, 16)
            rv.setSpacing(8)
            rh = QHBoxLayout()
            rt = QVBoxLayout()
            rt.setSpacing(2)
            self.rule_title_lbl = QLabel("")
            self.rule_title_lbl.setObjectName("cardTitle")
            self.rule_sub_lbl = QLabel("")
            self.rule_sub_lbl.setObjectName("cardSub")
            rt.addWidget(self.rule_title_lbl)
            rt.addWidget(self.rule_sub_lbl)
            rh.addLayout(rt)
            rh.addStretch()
            self.btn_copy_rule = QPushButton("")
            self.btn_copy_rule.setObjectName("btnSecondary")
            self.btn_copy_rule.setCursor(Qt.PointingHandCursor)
            self.btn_copy_rule.clicked.connect(self._on_copy_rule)
            rh.addWidget(self.btn_copy_rule)
            rv.addLayout(rh)

            self.rule_box = QPlainTextEdit()
            self.rule_box.setObjectName("logBox")
            self.rule_box.setReadOnly(True)
            self.rule_box.setMinimumHeight(140)
            rv.addWidget(self.rule_box, 1)
            v.addWidget(rc, 1)
            return page

        # ---- Navigation & UI Localization ----
        def _switch_page(self, key: str) -> None:
            order = {"overview": 0, "languages": 1, "dict": 2, "guide": 3}
            self.stack.setCurrentIndex(order.get(key, 0))
            for k, btn in self.nav_btns.items():
                btn.setProperty("active", "true" if k == key else "false")
                btn.style().unpolish(btn)
                btn.style().polish(btn)

        def _on_ui_lang_changed(self) -> None:
            code = self.ui_lang_combo.currentData()
            if code and code != self.ui_lang:
                self.ui_lang = code
                self._apply_ui_strings()
                if self.current_status:
                    self._render_status(self.current_status)

        def _apply_ui_strings(self) -> None:
            self.brand_sub_lbl.setText(self.tr_ui("brandSub"))
            self.nav_btns["overview"].setText(f"  {self.tr_ui('navOverview')}")
            self.nav_btns["languages"].setText(f"  {self.tr_ui('navLanguages')}")
            self.nav_btns["dict"].setText(f"  {self.tr_ui('navDict')}")
            self.nav_btns["guide"].setText(f"  {self.tr_ui('navGuide')}")
            self.ui_lang_lbl.setText(self.tr_ui("uiLangLabel"))

            self.ov_title_lbl.setText(self.tr_ui("navOverview"))
            self.run_title_lbl.setText(self.tr_ui("runningTitle"))
            self.run_desc_lbl.setText(self.tr_ui("runningDesc"))
            self.btn_quit_app.setText(self.tr_ui("btnQuitApp"))
            self.card_target_lbl.setText(self.tr_ui("cardTarget"))
            self.card_target_sub_lbl.setText(self.tr_ui("cardTargetSub"))
            self.btn_browse.setText(self.tr_ui("btnBrowse"))
            self.btn_refresh.setText(self.tr_ui("btnRefresh"))
            self.kpi_titles["version"].setText(self.tr_ui("kpiVersion"))
            self.kpi_titles["locale"].setText(self.tr_ui("kpiLocale"))
            self.kpi_titles["integrity"].setText(self.tr_ui("kpiIntegrity"))
            self.kpi_titles["backup"].setText(self.tr_ui("kpiBackup"))
            self.card_action_lbl.setText(self.tr_ui("cardAction"))
            self.btn_restore.setText(self.tr_ui("btnRestore"))
            self.btn_dry_run.setText(self.tr_ui("btnDryRun"))
            self.btn_launch.setText(self.tr_ui("btnLaunch"))
            self.card_log_lbl.setText(self.tr_ui("cardLog"))
            self.card_log_sub_lbl.setText(self.tr_ui("cardLogSub"))
            self.btn_copy_log.setText(self.tr_ui("btnCopyLog"))
            self.btn_clear_log.setText(self.tr_ui("btnClear"))

            tmeta = patcher.get_locale_meta(self.target_locale)
            self.btn_apply.setText(self.tr_ui("btnApplyFmt", name=tmeta.get("nativeName", self.target_locale)))

            self.lang_title_lbl.setText(self.tr_ui("langTitle"))
            self.lang_sub_lbl.setText(self.tr_ui("langSub"))

            self.dict_page_title.setText(self.tr_ui("navDict"))
            self.dict_builtin_lbl.setText(self.tr_ui("dictBuiltin"))
            self.search_edit.setPlaceholderText(self.tr_ui("dictSearchPh"))
            self.dict_ov_lbl.setText(self.tr_ui("dictOverride"))
            self.dict_ov_sub_lbl.setText(self.tr_ui("dictOverrideSub"))
            self.ov_en_edit.setPlaceholderText(self.tr_ui("dictEnPh"))
            self.ov_loc_edit.setPlaceholderText(self.tr_ui("dictZhPh"))
            self.btn_ov_add.setText(self.tr_ui("btnAdd"))
            self.btn_ov_del.setText(self.tr_ui("btnDel"))
            self.btn_ov_import.setText(self.tr_ui("btnImport"))
            self.btn_ov_save.setText(self.tr_ui("btnSave"))
            self.btn_ov_save_apply.setText(self.tr_ui("btnSaveApply"))
            self.builtin_table.setHorizontalHeaderLabels([self.tr_ui("colEn"), self.tr_ui("colLoc")])
            self.ov_table.setHorizontalHeaderLabels([self.tr_ui("colEn"), self.tr_ui("colLoc")])

            self.guide_page_title.setText(self.tr_ui("navGuide"))
            self.guide_title_lbl.setText(self.tr_ui("guideTitle"))
            self.guide_sub_lbl.setText(self.tr_ui("guideSub"))
            self.guide_body_lbl.setText(self.tr_ui("guideBody"))
            self.rule_title_lbl.setText(self.tr_ui("ruleTitle"))
            self.rule_sub_lbl.setText(self.tr_ui("ruleSub"))
            self.btn_copy_rule.setText(self.tr_ui("btnCopyRule"))

            if not self.log_box.toPlainText().strip():
                self._append_log(self.tr_ui("logReady"))

        # ---- Helpers ----
        def _show_toast(self, msg: str) -> None:
            self.toast_lbl.setText(msg)
            self.toast_lbl.adjustSize()
            x = max(16, self.width() - self.toast_lbl.width() - 26)
            y = max(16, self.height() - self.toast_lbl.height() - 22)
            self.toast_lbl.move(x, y)
            self.toast_lbl.show()
            self.toast_lbl.raise_()
            self._toast_timer.start(2600)

        def resizeEvent(self, event: Any) -> None:
            super().resizeEvent(event)
            if self.toast_lbl.isVisible():
                x = max(16, self.width() - self.toast_lbl.width() - 26)
                y = max(16, self.height() - self.toast_lbl.height() - 22)
                self.toast_lbl.move(x, y)

        def _append_log(self, text: str) -> None:
            ts = time.strftime("%H:%M:%S")
            self.log_box.appendPlainText(f"[{ts}] {text}")
            sb = self.log_box.verticalScrollBar()
            sb.setValue(sb.maximum())

        def _set_busy(self, busy: bool) -> None:
            self.busy = busy
            for btn in (self.btn_apply, self.btn_dry_run, self.btn_browse, self.btn_refresh):
                btn.setEnabled(not busy)
            can_restore = bool(self.current_status and self.current_status.get("backup", {}).get("exists"))
            self.btn_restore.setEnabled((not busy) and can_restore)

        # ---- Status & Polling ----
        def _poll_running(self) -> None:
            if self.busy or self.current_status is None:
                return
            running = patcher.is_antigravity_running()
            if self.current_status.get("running") != running:
                self.current_status["running"] = running
                self.running_banner.setVisible(running)

        def refresh_status(self, toast: bool = False) -> None:
            custom = self.path_edit.text().strip() or None
            status = collect_status(custom)
            self._render_status(status)
            if toast:
                self._show_toast(self.tr_ui("toastRefreshed"))

        def _render_status(self, s: Dict[str, Any]) -> None:
            self.current_status = s
            self.running_banner.setVisible(bool(s.get("running")))

            # Update locale cards
            installed_code = s.get("installedLocale")
            for info in s.get("locales", []):
                code = str(info.get("code", ""))
                card = self.locale_cards.get(code)
                if card:
                    stats = self.tr_ui(
                        "langExactFmt",
                        e=info.get("exactCount", 0),
                        p=info.get("patternCount", 0),
                        m=info.get("menuCount", 0),
                    )
                    card.set_state(
                        selected=(code == self.target_locale),
                        installed=(code == installed_code),
                        sel_text=self.tr_ui("langSelected"),
                        inst_text=self.tr_ui("langInstalled"),
                        stats_text=stats,
                    )
                    if code == self.target_locale:
                        self.action_summary_lbl.setText(f"{info.get('nativeName', code)} · {stats}")

            tmeta = patcher.get_locale_meta(self.target_locale)
            self.btn_apply.setText(self.tr_ui("btnApplyFmt", name=tmeta.get("nativeName", self.target_locale)))

            if not s.get("found"):
                self.err_lbl.setText(s.get("error", ""))
                self.error_banner.show()
                self.status_badge.setObjectName("badgeRed")
                self.status_badge.setText(f"●  {self.tr_ui('statusMissing')}")
                self.status_badge.style().unpolish(self.status_badge)
                self.status_badge.style().polish(self.status_badge)
                for lbl in self.kpi_vals.values():
                    lbl.setText("—")
                self.btn_restore.setEnabled(False)
                return

            self.error_banner.hide()
            if not self.path_edit.text().strip():
                self.path_edit.setText(s.get("asarPath", ""))

            self.kpi_vals["version"].setText(f"v{s.get('version', '?')}")
            if installed_code:
                im = patcher.get_locale_meta(installed_code)
                self.kpi_vals["locale"].setText(f"{im.get('nativeName')} ({installed_code})")
                self.status_badge.setObjectName("badgeGreen")
                self.status_badge.setText(f"●  {self.tr_ui('statusPatched')} · {installed_code}")
            else:
                self.kpi_vals["locale"].setText(self.tr_ui("enOriginalName"))
                self.status_badge.setObjectName("badgeNeutral")
                self.status_badge.setText(f"●  {self.tr_ui('statusOriginal')}")
            self.status_badge.style().unpolish(self.status_badge)
            self.status_badge.style().polish(self.status_badge)

            ok = bool(s.get("integrityOk"))
            self.kpi_vals["integrity"].setText(self.tr_ui("integrityOk") if ok else self.tr_ui("integrityFail"))
            self.kpi_vals["integrity"].setStyleSheet(
                f"font-size:13px; font-weight:700; color:{'#246F4C' if ok else '#B43838'};"
            )
            bkp = s.get("backup", {})
            self.kpi_vals["backup"].setText(
                f"v{bkp.get('version')}" if bkp.get("exists") else self.tr_ui("backupNone")
            )
            if not self.busy:
                self.btn_restore.setEnabled(bool(bkp.get("exists")))

        # ---- Actions ----
        def _on_select_locale(self, code: str) -> None:
            self.target_locale = code
            self._load_dicts()
            if self.current_status:
                self._render_status(self.current_status)
            meta = patcher.get_locale_meta(code)
            self._show_toast(self.tr_ui("toastLangSet", name=meta.get("nativeName", code)))

        def _on_browse(self) -> None:
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Select Antigravity app.asar",
                "",
                "Electron ASAR (*.asar);;All Files (*.*)",
            )
            if path:
                self.path_edit.setText(path)
                self.refresh_status(toast=True)

        def _start_worker(
            self,
            fn: Callable[[], Tuple[int, str, Dict[str, Any]]],
            ok_msg: str,
            fail_msg: str,
        ) -> None:
            if self.busy:
                return
            self._set_busy(True)
            self.worker = ActionWorker(fn, ok_msg, fail_msg, self)
            self.worker.finished_signal.connect(self._on_worker_done)
            self.worker.start()

        def _on_worker_done(self, rc: int, log: str, status: Dict[str, Any], ok_msg: str, fail_msg: str) -> None:
            self._append_log(log or (ok_msg if rc == 0 else fail_msg))
            self._render_status(status)
            self._set_busy(False)
            self._show_toast(ok_msg if rc == 0 else fail_msg)

        def _on_apply(self, dry_run: bool) -> None:
            custom = self.path_edit.text().strip() or None
            loc = self.target_locale

            def work() -> Tuple[int, str, Dict[str, Any]]:
                rc, log = run_patcher_action(
                    patcher.cmd_apply,
                    asar=custom,
                    backup_dir=None,
                    locale=loc,
                    dry_run=dry_run,
                    force=False,
                )
                return rc, log, collect_status(custom)

            self._start_worker(
                work,
                self.tr_ui("toastDryOk") if dry_run else self.tr_ui("toastApplied"),
                self.tr_ui("toastFailed"),
            )

        def _on_restore(self) -> None:
            ans = QMessageBox.question(
                self,
                self.tr_ui("restoreConfirmTitle"),
                self.tr_ui("restoreConfirmMsg"),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
            custom = self.path_edit.text().strip() or None

            def work() -> Tuple[int, str, Dict[str, Any]]:
                rc, log = run_patcher_action(
                    patcher.cmd_restore,
                    asar=custom,
                    backup_dir=None,
                    force=False,
                )
                return rc, log, collect_status(custom)

            self._start_worker(work, self.tr_ui("toastRestored"), self.tr_ui("toastFailed"))

        def _on_launch_app(self) -> None:
            custom = self.path_edit.text().strip() or None
            try:
                asar_path = patcher.resolve_asar_path(custom)
                exe_path = resolve_executable_from_asar(asar_path)
                if not exe_path:
                    self._show_toast(self.tr_ui("statusMissing"))
                    return
                if sys.platform == "win32":
                    subprocess.Popen([str(exe_path)], close_fds=True)
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(exe_path)], close_fds=True)
                self._append_log(f"Launched: {exe_path}")
                QTimer.singleShot(1500, self.refresh_status)
            except Exception as exc:
                self._append_log(f"Launch failed: {exc}")
                self._show_toast(self.tr_ui("toastFailed"))

        def _on_close_app(self) -> None:
            if sys.platform != "win32":
                self._show_toast(self.tr_ui("toastQuitStill"))
                return
            custom = self.path_edit.text().strip() or None

            def work() -> Tuple[int, str, Dict[str, Any]]:
                subprocess.run(
                    ["taskkill", "/IM", "Antigravity.exe"],
                    capture_output=True,
                    text=True,
                    errors="ignore",
                    **_hidden_subprocess_kwargs(),
                )
                time.sleep(1.2)
                if patcher.is_antigravity_running():
                    return 1, self.tr_ui("toastQuitStill"), collect_status(custom)
                return 0, self.tr_ui("toastQuitted"), collect_status(custom)

            self._start_worker(work, self.tr_ui("toastQuitted"), self.tr_ui("toastQuitStill"))

        # ---- Dictionary ----
        def _load_dicts(self) -> None:
            try:
                exact, _, _ = patcher.load_dictionaries(self.target_locale, include_override=False)
                self.builtin_entries = sorted(exact.items(), key=lambda kv: kv[0].lower())
            except Exception:
                self.builtin_entries = []
            ov = load_override_data().get("exact", {})
            self.override_exact = dict(ov) if isinstance(ov, dict) else {}
            self._render_builtin_table()
            self._render_ov_table()

        def _render_builtin_table(self) -> None:
            kw = self.search_edit.text().strip().lower()
            rows = [(en, zh) for en, zh in self.builtin_entries if not kw or kw in en.lower() or kw in zh.lower()][:400]
            self.builtin_table.setRowCount(len(rows))
            for i, (en, zh) in enumerate(rows):
                self.builtin_table.setItem(i, 0, QTableWidgetItem(en))
                self.builtin_table.setItem(i, 1, QTableWidgetItem(zh))

        def _render_ov_table(self) -> None:
            rows = sorted(self.override_exact.items(), key=lambda kv: kv[0].lower())
            self.ov_table.setRowCount(len(rows))
            for i, (en, zh) in enumerate(rows):
                self.ov_table.setItem(i, 0, QTableWidgetItem(en))
                self.ov_table.setItem(i, 1, QTableWidgetItem(zh))

        def _on_pick_builtin(self, row: int, _col: int) -> None:
            en_item = self.builtin_table.item(row, 0)
            loc_item = self.builtin_table.item(row, 1)
            if en_item and loc_item:
                self.ov_en_edit.setText(en_item.text())
                self.ov_loc_edit.setText(loc_item.text())

        def _on_ov_add(self) -> None:
            en = self.ov_en_edit.text().strip()
            loc = self.ov_loc_edit.text().strip()
            if not en or not loc:
                return
            self.override_exact[en] = loc
            self.ov_en_edit.clear()
            self.ov_loc_edit.clear()
            self._render_ov_table()

        def _on_ov_delete(self) -> None:
            row = self.ov_table.currentRow()
            if row < 0:
                return
            item = self.ov_table.item(row, 0)
            if item:
                self.override_exact.pop(item.text(), None)
                self._render_ov_table()

        def _on_ov_import(self) -> None:
            text = QApplication.clipboard().text().strip()
            try:
                data = json.loads(text)
                if not isinstance(data, dict):
                    raise ValueError("not dict")
                count = 0
                for k, v in data.items():
                    ks = str(k).strip()
                    vs = str(v).strip()
                    if ks:
                        self.override_exact[ks] = vs
                        count += 1
                self._render_ov_table()
                self._show_toast(self.tr_ui("toastImported", n=count))
            except Exception:
                self._show_toast(self.tr_ui("toastImportFail"))

        def _on_ov_save(self, and_apply: bool) -> None:
            n = save_override_exact(self.override_exact)
            self._load_dicts()
            self._show_toast(self.tr_ui("toastSaved", n=n))
            if and_apply:
                self._switch_page("overview")
                self._on_apply(False)

        def _load_optional_rule(self) -> None:
            txt = OPTIONAL_RULE_PATH.read_text(encoding="utf-8") if OPTIONAL_RULE_PATH.is_file() else ""
            self.rule_box.setPlainText(txt)

        def _on_copy_rule(self) -> None:
            QApplication.clipboard().setText(self.rule_box.toPlainText().strip())
            self._show_toast(self.tr_ui("toastCopied"))

        def _on_copy_log(self) -> None:
            QApplication.clipboard().setText(self.log_box.toPlainText().strip())
            self._show_toast(self.tr_ui("toastCopied"))

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLESHEET)

    win = MainWindow()
    win.show()
    rc = app.exec_()

    if sys.platform == "win32" and mutex and mutex != 1:
        try:
            ctypes.windll.kernel32.CloseHandle(mutex)
        except Exception:
            pass
    return int(rc)


def _run_tkinter_fallback(mutex: int) -> int:
    """Minimal zero-dependency fallback when PyQt5 is not installed."""
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry("680x440")
    root.configure(bg="#F5F4EF")

    ttk.Label(root, text="Antigravity i18n Manager (Fallback UI — install PyQt5 for modern GUI)").pack(pady=(16, 6))
    loc_var = tk.StringVar(value=patcher.get_default_locale())
    codes = [str(x.get("code")) for x in patcher.list_locales()]
    ttk.Combobox(root, textvariable=loc_var, values=codes, state="readonly").pack(pady=6)
    log = tk.Text(root, height=14, width=78)
    log.pack(padx=14, pady=10, fill="both", expand=True)

    def do_apply() -> None:
        rc, out = run_patcher_action(patcher.cmd_apply, asar=None, backup_dir=None, locale=loc_var.get(), dry_run=False, force=False)
        log.insert("end", out + "\n\n")
        if rc == 0:
            messagebox.showinfo(APP_TITLE, "Applied! Restart Antigravity.")

    def do_restore() -> None:
        rc, out = run_patcher_action(patcher.cmd_restore, asar=None, backup_dir=None, force=False)
        log.insert("end", out + "\n\n")

    btns = ttk.Frame(root)
    btns.pack(pady=(0, 14))
    ttk.Button(btns, text="Apply Locale", command=do_apply).pack(side="left", padx=6)
    ttk.Button(btns, text="Restore English", command=do_restore).pack(side="left", padx=6)

    root.mainloop()
    if sys.platform == "win32" and mutex and mutex != 1:
        try:
            ctypes.windll.kernel32.CloseHandle(mutex)
        except Exception:
            pass
    return 0


def main() -> int:
    mutex = _acquire_single_instance()
    if mutex is None:
        return 0
    try:
        import PyQt5  # noqa: F401
        return _run_pyqt5(mutex)
    except ImportError:
        return _run_tkinter_fallback(mutex)


if __name__ == "__main__":
    raise SystemExit(main())
