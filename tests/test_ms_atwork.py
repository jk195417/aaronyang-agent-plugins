# /// script
# requires-python = ">=3.12"
# dependencies = ["python-dotenv"]
# ///
"""Offline checks for ms-atwork cross-platform helpers: uv run tests/test_ms_atwork.py"""

import csv
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent / "plugins/ms-atwork/skills/aaronyang-ms-atwork-download/scripts"),
)

import browser as b  # noqa: E402
import config  # noqa: E402
import download as d  # noqa: E402


def test_candidate_specs():
    assert b.candidate_specs(env={}) == [
        b.BrowserSpec("msedge", channel="msedge"),
        b.BrowserSpec("chrome", channel="chrome"),
    ]
    assert b.candidate_specs(env={"MS_BROWSER": "Chrome"}) == [
        b.BrowserSpec("chrome", channel="chrome"),
    ]
    assert b.candidate_specs(choice="edge", env={"MS_BROWSER": "chrome"}) == [
        b.BrowserSpec("msedge", channel="msedge"),
    ]
    custom = b.candidate_specs(choice="~/bin/brave", env={})
    assert custom == [b.BrowserSpec("custom", executable_path=str(Path("~/bin/brave").expanduser()))]
    assert custom[0].launch_kwargs() == {"executable_path": str(Path("~/bin/brave").expanduser())}
    assert b.BrowserSpec("chrome", channel="chrome").launch_kwargs() == {"channel": "chrome"}


def test_profile_dir_per_os():
    fake_home = Path("/Users/alice")
    # Windows Edge keeps the legacy profile path so existing MFA trust is preserved.
    assert b.profile_dir("msedge", platform="win32", env={"LOCALAPPDATA": "/Local"}, home=fake_home) == (
        Path("/Local/ms-atwork-profile")
    )
    assert b.profile_dir("chrome", platform="win32", env={"LOCALAPPDATA": "/Local"}, home=fake_home) == (
        Path("/Local/ms-atwork-profile-chrome")
    )
    assert b.profile_dir("chrome", platform="darwin", env={}, home=fake_home) == (
        fake_home / "Library" / "Application Support" / "ms-atwork" / "chrome-profile"
    )
    assert b.profile_dir("chrome", platform="linux", env={}, home=fake_home) == (
        fake_home / ".local" / "share" / "ms-atwork" / "chrome-profile"
    )
    assert b.profile_dir("chrome", platform="linux", env={"XDG_DATA_HOME": "/xdg"}, home=fake_home) == (
        Path("/xdg/ms-atwork/chrome-profile")
    )


def test_launch_args():
    assert "--disable-features=msEdgeSidebarV2" in b.launch_args("msedge")
    assert "--disable-features=msEdgeSidebarV2" not in b.launch_args("chrome")
    assert "--disable-blink-features=AutomationControlled" in b.launch_args("chrome")


def test_open_browser_fallback_and_errors():
    class FakePage:
        def __init__(self):
            self.url = "about:blank"
            self.visited = []

        def goto(self, url, **kwargs):
            self.url = url
            self.visited.append(url)

    class FakeContext:
        def __init__(self):
            self.pages = [FakePage()]
            self.closed = False

        def close(self):
            self.closed = True

    with tempfile.TemporaryDirectory() as tmp:
        orig_profile_dir = b.profile_dir
        b.profile_dir = lambda name, **kw: Path(tmp) / name
        try:
            # 1. Missing msedge falls back cleanly to chrome.
            calls = []

            def launch_fallback(user_data_dir, **kwargs):
                calls.append(kwargs.get("channel"))
                if kwargs.get("channel") == "msedge":
                    raise RuntimeError("Chromium distribution 'msedge' is not found at /Applications/Edge")
                return FakeContext()

            pw = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=launch_fallback))
            ctx, spec = b.open_browser(pw)
            assert calls == ["msedge", "chrome"]
            assert spec == b.BrowserSpec("chrome", channel="chrome")
            assert ctx.pages[0].visited == [b.START_URL]

            # 2. Non-missing failure on msedge (e.g. profile lock) must NOT silently fall back.
            def launch_locked(user_data_dir, **kwargs):
                raise RuntimeError("ProcessSingleton: profile is already in use")

            pw_locked = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=launch_locked))
            try:
                b.open_browser(pw_locked)
                raise AssertionError("expected RuntimeError")
            except RuntimeError as exc:
                assert "already in use" in str(exc)

            # 3. Missing both browsers exits cleanly.
            def launch_none(user_data_dir, **kwargs):
                raise RuntimeError("Executable doesn't exist")

            pw_none = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=launch_none))
            try:
                b.open_browser(pw_none)
                raise AssertionError("expected SystemExit")
            except SystemExit as exc:
                assert "找不到可用的 Microsoft Edge 或 Google Chrome" in str(exc)

            # 4. Missing custom executable exits cleanly.
            try:
                b.open_browser(pw, choice=str(Path(tmp) / "no-such-browser"))
                raise AssertionError("expected SystemExit")
            except SystemExit as exc:
                assert "找不到指定的瀏覽器" in str(exc)
        finally:
            b.profile_dir = orig_profile_dir


def test_store_windows_ledger_compat_and_posix_write():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Seed files + legacy Windows backslash ledger (as synced from OneDrive).
        (root / "對帳單").mkdir()
        q3 = root / "對帳單" / "Q3.pdf"
        q3.write_bytes(b"%PDF-1.4 q3")
        (root / "稅務" / "2025 tax year").mkdir(parents=True)
        tax_pdf = root / "稅務" / "2025 tax year" / "1042S.pdf"
        tax_pdf.write_bytes(b"%PDF-1.4 1042s")

        legacy_ledger = {
            "doc|Quarterly Statement|30-Sep-2026|01-Oct-2026|1": {
                "category": "對帳單",
                "type": "Quarterly Statement",
                "doc_date": "30-Sep-2026",
                "posted": "01-Oct-2026",
                "path": r"對帳單\Q3.pdf",
                "size": q3.stat().st_size,
                "source": "Account Documents",
            },
            "taxfile|2025|1042S.pdf": {
                "category": "稅務",
                "type": "Tax year ZIP 內容",
                "doc_date": "2025",
                "posted": "",
                "path": r"稅務\2025 tax year\1042S.pdf",
                "size": tax_pdf.stat().st_size,
                "source": "2025.zip",
            },
        }
        (root / ".download_state.json").write_text(json.dumps(legacy_ledger, ensure_ascii=False), "utf-8")

        store = d.Store(root)
        # Legacy backslash entries must match existing files on POSIX.
        assert store.done("doc|Quarterly Statement|30-Sep-2026|01-Oct-2026|1") is True
        assert store.done("taxfile|2025|1042S.pdf") is True
        assert store.done("missing|key") is False

        # New writes use POSIX '/' and proper nested folders.
        store.record("taxfile|2026|W8.pdf", "稅務/2026 tax year", "W8.pdf", b"%PDF-1.4 w8", "Tax year ZIP 內容", "2026")
        saved = json.loads((root / ".download_state.json").read_text("utf-8"))
        assert saved["taxfile|2026|W8.pdf"]["path"] == "稅務/2026 tax year/W8.pdf"
        assert saved["taxfile|2026|W8.pdf"]["category"] == "稅務"
        assert (root / "稅務" / "2026 tax year" / "W8.pdf").exists()

        # Manifest must extract clean basenames for BOTH legacy '\' and new '/' paths.
        store.write_manifest()
        with (root / "manifest.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh))
        names = {r[4] for r in rows[1:]}
        assert names == {"Q3.pdf", "1042S.pdf", "W8.pdf"}


def test_config_output_dir_expanduser():
    prev = os.environ.get("MS_OUTPUT_DIR")
    try:
        os.environ["MS_OUTPUT_DIR"] = "~/OneDrive/Morgan Stanley"
        assert config.output_dir() == Path.home() / "OneDrive" / "Morgan Stanley"
    finally:
        if prev is None:
            os.environ.pop("MS_OUTPUT_DIR", None)
        else:
            os.environ["MS_OUTPUT_DIR"] = prev


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed")
