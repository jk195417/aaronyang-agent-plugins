"""啟動專用瀏覽器（持久化 profile，有畫面），供下載腳本操作。

登入一律由使用者在視窗內手動完成；本工具不讀取、不儲存帳密。
透過 Playwright 原生通道啟動本機 Edge 或 Chrome，跑完自動關閉，不開本機除錯埠。
"""
from __future__ import annotations

import os
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

START_URL = "https://atwork.morganstanley.com"
LOGGED_IN_MARK = "/solium/servlet/ui/"
BROWSER_ENV = "MS_BROWSER"
BROWSER_ALIASES = {
    "edge": "msedge",
    "msedge": "msedge",
    "chrome": "chrome",
}
DEFAULT_CHANNELS = ("msedge", "chrome")
_MISSING_HINTS = (
    "not found",
    "executable doesn't exist",
    "failed to find",
    "cannot find",
    "enoent",
)


@dataclass(frozen=True)
class BrowserSpec:
    name: str
    channel: str | None = None
    executable_path: str | None = None

    def launch_kwargs(self) -> dict[str, str]:
        if self.channel is not None:
            return {"channel": self.channel}
        assert self.executable_path is not None
        return {"executable_path": self.executable_path}


def candidate_specs(choice: str | None = None, env: Mapping[str, str] | None = None) -> list[BrowserSpec]:
    """依命令列參數或 MS_BROWSER 決定要嘗試的瀏覽器清單（預設 Edge → Chrome）。"""
    env_map = env if env is not None else os.environ
    raw = (choice or env_map.get(BROWSER_ENV, "")).strip()
    if not raw:
        return [BrowserSpec(ch, channel=ch) for ch in DEFAULT_CHANNELS]
    alias = BROWSER_ALIASES.get(raw.lower())
    if alias:
        return [BrowserSpec(alias, channel=alias)]
    return [BrowserSpec("custom", executable_path=str(Path(raw).expanduser()))]


def profile_dir(
    browser_name: str,
    *,
    platform: str | None = None,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
) -> Path:
    """各 OS 專用、不進雲端同步的持久化 profile 目錄。"""
    plat = platform or sys.platform
    env_map = env if env is not None else os.environ
    user_home = home if home is not None else Path.home()
    if plat == "win32":
        local = env_map.get("LOCALAPPDATA", "").strip()
        base = Path(local) if local else user_home / "AppData" / "Local"
        # 保留既有 Windows + Edge 的 profile 路徑，升級後無需重新建立 MFA 信任。
        if browser_name == "msedge":
            return base / "ms-atwork-profile"
        return base / f"ms-atwork-profile-{browser_name}"
    if plat == "darwin":
        return user_home / "Library" / "Application Support" / "ms-atwork" / f"{browser_name}-profile"
    xdg = env_map.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else user_home / ".local" / "share"
    return base / "ms-atwork" / f"{browser_name}-profile"


def launch_args(browser_name: str) -> list[str]:
    args = ["--disable-blink-features=AutomationControlled"]
    if browser_name == "msedge":
        args.append("--disable-features=msEdgeSidebarV2")
    return args


def _is_missing_browser_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(hint in msg for hint in _MISSING_HINTS)


def open_browser(pw, choice: str | None = None):
    """開啟持久化專用瀏覽器並導向登入頁，回傳 (context, BrowserSpec)。"""
    specs = candidate_specs(choice)
    last_missing: Exception | None = None
    for spec in specs:
        if spec.executable_path and not Path(spec.executable_path).exists():
            raise SystemExit(
                f"找不到指定的瀏覽器：{spec.executable_path}（可填 edge、chrome 或 Chromium 系執行檔路徑）"
            )
        pdir = profile_dir(spec.name)
        pdir.mkdir(parents=True, exist_ok=True)
        try:
            ctx = pw.chromium.launch_persistent_context(
                str(pdir),
                **spec.launch_kwargs(),
                headless=False,
                no_viewport=True,
                ignore_default_args=["--enable-automation"],
                args=launch_args(spec.name),
            )
        except Exception as exc:  # noqa: BLE001
            if len(specs) > 1 and _is_missing_browser_error(exc):
                last_missing = exc
                continue
            raise
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            if LOGGED_IN_MARK not in page.url and START_URL not in page.url:
                page.goto(START_URL, wait_until="domcontentloaded", timeout=30_000)
        except BaseException:
            ctx.close()
            raise
        return ctx, spec
    raise SystemExit(
        "找不到可用的 Microsoft Edge 或 Google Chrome；請安裝其中之一，"
        f"或用 --browser / {BROWSER_ENV} 指定 Chromium 系瀏覽器路徑。（最後錯誤：{last_missing}）"
    )


def find_site_page(context):
    """回傳已登入的分頁；沒有就回傳 None。"""
    for page in context.pages:
        if LOGGED_IN_MARK in page.url:
            return page
    return None


def wait_for_login(context, timeout_s: int = 1800):
    deadline = time.time() + timeout_s
    announced = False
    while time.time() < deadline:
        page = find_site_page(context)
        if page is not None:
            return page
        if not announced:
            print("請在開啟的瀏覽器視窗手動登入 Morgan Stanley at Work（含 MFA）……", flush=True)
            announced = True
        if not context.pages:
            raise SystemExit("瀏覽器視窗已關閉，取消下載")
        # 不能用 time.sleep：sync API 要靠 Playwright 呼叫才會處理事件，否則 page.url 不會更新
        try:
            context.pages[0].wait_for_timeout(2000)
        except Exception:  # noqa: BLE001
            if not context.pages:
                raise SystemExit("瀏覽器視窗已關閉，取消下載")
            raise
    raise SystemExit("等待登入逾時")
