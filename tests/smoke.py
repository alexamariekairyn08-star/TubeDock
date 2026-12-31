import pathlib
import tempfile

from playwright.sync_api import sync_playwright

edge = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


def launch(p, home, ext):
    return p.chromium.launch_persistent_context(
        home,
        executable_path=edge,
        headless=True,
        ignore_default_args=["--disable-extensions"],
        args=[
            "--disable-sync",
            "--no-first-run",
            f"--load-extension={ext}",
            f"--disable-extensions-except={ext}",
        ],
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, sync_playwright() as p:
        c = launch(p, home, pathlib.Path("extension").resolve())
        c.pages[0].wait_for_timeout(2000)
        print([s.url for s in c.service_workers])
        page = c.pages[0]
        page.goto("edge://extensions/")
        print(page.locator("body").inner_text()[:450])
        c.close()
