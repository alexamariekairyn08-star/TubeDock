import json
import shutil
import sys
import tempfile
from pathlib import Path

from media import fixtures
from smoke import launch, sync_playwright

sys.path.insert(0, str(Path("host").resolve()))
import engine

BASE = Path.home() / "Library/Application Support"
name = "app.tubedock.edge.json"
manifest = BASE / "Microsoft Edge/NativeMessagingHosts" / name
source = Path("extension").resolve()


def run(tmp, p):
    home = tmp / "user"
    hosts = home / "NativeMessagingHosts"
    hosts.mkdir(parents=True)
    out = tmp / "output"
    runner = tmp / "native"
    runner.write_text(f"""#!{sys.executable}
import json,sys,os
sys.path.insert(0,{str(Path("host").resolve())!r})
from pathlib import Path
import engine,bridge
engine.HOME=Path({str(out)!r})
def extract(ydl,url,**kwargs):
    import time
    info=json.loads(Path({str(tmp / "fixture.json")!r}).read_text())
    if "/playlist?" in url:
        return {{"title":"TubeDock Playlist","entries":[{{"id":"test0000001","title":"Test"}}]}}
    info["id"]=url[-11:]
    if info["id"]!="test0000001":time.sleep(2)
    if info["id"]=="test0000004" and not (engine.HOME/"retry").exists():raise engine.Problem("模拟连接中断")
    return info
engine.YoutubeDL.extract_info=extract
bridge.output=os.fdopen(os.dup(1),'wb')
os.dup2(2,1)
bridge.main()
""")
    runner.chmod(0o700)
    (hosts / name).write_text(
        json.dumps(dict(json.loads(manifest.read_text()), path=str(runner)))
    )
    ext = tmp / "extension"
    shutil.copytree(source, ext)
    # Inspect DOM nodes with Playwright in this disposable build only.
    script = ext / "panel.js"
    script.write_text(script.read_text().replace('mode: "closed"', 'mode: "open"'))
    c = launch(p, str(home), ext)
    page = c.pages[0]
    page.set_default_timeout(14000)
    page.on("pageerror", lambda e: print("PAGE ERROR", e, flush=True))
    page.on(
        "console",
        lambda msg: print(msg.text[:300], flush=True) if msg.type == "error" else None,
    )
    page.route(
        "**/*",
        lambda route: route.fulfill(
            content_type="text/html; charset=utf-8",
            body="""
    <!doctype html><html lang="zh"><style>body{background:#e8ecef;margin:30px}#actions-inner{display:flex;justify-content:flex-end}</style>
    <ytd-watch-metadata><h1>TubeDock 测试片</h1><div id="actions-inner"></div></ytd-watch-metadata></html>""",
        ),
    )
    c.add_cookies(
        [
            {
                "domain": ".youtube.com",
                "path": "/",
                "name": "LOGIN_INFO",
                "value": "test-only",
                "secure": True,
                "httpOnly": True,
            }
        ]
    )
    page.goto("https://www.youtube.com/")

    def spa(path):
        page.evaluate(
            "p=>{history.pushState({},'',p); document.dispatchEvent(new Event('yt-navigate-finish'))}",
            path,
        )

    spa("/watch?v=test0000001")
    menu = page.get_by_role("button", name="选择画质和音轨")
    menu.click()
    page.locator(".tracks input").first.wait_for(state="attached")
    assert "使用当前登录" in page.locator(".meta").inner_text()
    assert page.locator("section select").nth(1).input_value() == "smart"
    print("PASS home to watch without reload, simulated session, smart MP4 default")
    page.set_viewport_size({"width": 1200, "height": 940})
    page.screenshot(path="tests/panel.png")
    page.locator(".more > summary").click()
    page.get_by_text("截取片段与视频信息",exact=True).click()
    page.get_by_text("只导出指定片段").click()
    assert page.get_by_role("textbox", name="终点").input_value() == "00:00:03"
    page.get_by_text("只导出指定片段").click()
    page.locator("footer input").uncheck()
    page.get_by_role("button", name="重新读取").click()
    page.get_by_text("匿名访问", exact=False).wait_for()
    print("PASS opt out")
    page.locator(".sound > summary").click()
    page.locator(".tracks input").nth(1).check()
    page.locator("select").nth(1).select_option("mkv")
    page.locator("footer .start").click()
    page.get_by_text("已保存", exact=False).wait_for()
    assert len(engine.probe(next(out.glob("*.mkv")))["audio"]) == 2
    print("PASS full dual track MKV")
    page.get_by_role("button", name="仅视频").click()
    page.locator("select").nth(1).select_option("hevc")
    page.locator("footer .start").click()
    page.get_by_text("已保存", exact=False).wait_for()
    m = engine.probe(next(out.glob("*.mp4")))
    assert not m["audio"] and m["video"][0]["codec_name"] == "hevc"
    print("PASS silent HEVC")
    page.get_by_role("button", name="仅音频").click()
    page.locator("select").nth(1).select_option("mp3")
    page.locator("footer .start").click()
    page.get_by_text("已保存", exact=False).wait_for()
    assert len(list(out.glob("*.mp3"))) == 2
    print("PASS two audio exports")
    page.get_by_role("button", name="关闭").click()
    page.get_by_role("button", name="下载", exact=True).click()
    page.get_by_text("已保存", exact=False).wait_for()
    assert len(list(out.glob("*.mp4"))) == 2
    print("PASS quick")
    page.evaluate(
        "history.pushState({},'', '/'); document.dispatchEvent(new Event('yt-navigate-finish'))"
    )
    assert not menu.count()
    spa("/watch?v=test0000002")
    menu.click()
    page.locator(".tracks input").first.wait_for(state="attached")
    spa("/watch?v=test0000003")
    menu.click()
    page.locator(".tracks input").first.wait_for(state="attached")
    spa("/shorts/test0000001")
    menu.click()
    page.locator(".tracks input").first.wait_for(state="attached")
    print("PASS watch to watch and Shorts without reload")
    spa("/playlist?list=PLtest")
    page.get_by_role("button", name="批量下载").click()
    page.get_by_role("button", name="全选本页").click()
    page.get_by_role("button", name="加入队列 · 1 条").click()
    page.get_by_text("已加入 0 条，跳过 1 条", exact=False).wait_for()
    print("PASS playlist selection, duplicate prevention")
    manager = c.new_page()
    manager.set_default_timeout(15000)
    manager.set_viewport_size({"width": 366, "height": 824})
    manager.route("https://i.ytimg.com/**", lambda route: route.abort())
    manager.goto("chrome-extension://bplbmoahcjakhbcefnaekpmcgllnpoek/manager.html")

    def click(name):
        manager.get_by_role("button", name=name, exact=True).first.click()

    spa("/watch?v=test0000001")
    menu.click()
    page.locator(".modes").wait_for()
    click("设置")
    for appearance in ("dark", "light", "system"):
        manager.locator("#appearance").select_option(appearance)
        page.locator("#tubedock-action[data-theme="+appearance+"]").wait_for()
        manager.locator("html[data-theme="+appearance+"]").wait_for()
        for scheme in (["light","dark"] if appearance=="system" else ["light" if appearance=="dark" else "dark"]):
            page.emulate_media(color_scheme=scheme)
            manager.emulate_media(color_scheme=scheme)
            dark = (scheme if appearance=="system" else appearance)=="dark"
            bg = "rgb(28, 32, 38)" if dark else "rgb(255, 255, 255)"
            for loc in (page.locator("dialog"),manager.locator("body")):
                assert loc.evaluate("el=>getComputedStyle(el).backgroundColor")==bg
            if appearance=="dark":
                page.locator("dialog").screenshot(path="tests/dark-panel.png")
                click("历史")
                manager.screenshot(path="tests/dark-manager.png")
                click("设置")
    page.set_viewport_size({"width":355,"height":565})
    assert page.locator("dialog").evaluate("d=>d.scrollWidth<=d.clientWidth")
    page.set_viewport_size({"width":1200,"height":940})
    page.get_by_role("button",name="关闭").click()
    print("PASS forced light/dark and system theme sync, narrow dialog")
    click("历史")
    manager.locator("article").nth(3).wait_for()
    click("设置")
    manager.locator("#engine").get_by_text("随附版本", exact=False).or_(
        manager.get_by_text("随附版本", exact=False)
    ).first.wait_for()
    manager.locator("#parallel").select_option("1")
    folder = Path(
        tempfile.mkdtemp(prefix="TubeDock 测试 ", dir=Path.home() / "Downloads")
    )
    manager.locator("#directory").fill(str(folder))
    manager.locator("#pattern").fill("测试-{id}-{quality}")
    click("保存设置")
    manager.get_by_text("设置已保存").wait_for()
    click("任务")

    def submit(i):
        page.goto("https://www.youtube.com/watch?v=test000000" + str(i))
        page.get_by_role("button", name="下载", exact=True).click()

    submit(2)
    manager.locator("article.running").wait_for()
    submit(3)
    manager.locator("article.queued").wait_for()
    manager.locator("article.queued").get_by_role("button", name="取消").click()
    click("暂停")
    manager.locator("article.paused").wait_for()
    print("PASS single-job queue, cancel, pause")
    manager_url = manager.url
    c.close()
    c = launch(p, str(home), ext)
    page = c.pages[0]
    page.route(
        "**/*",
        lambda route: route.fulfill(
            content_type="text/html; charset=utf-8",
            body="<div id='actions-inner'></div>",
        ),
    )
    manager = c.new_page()
    manager.set_default_timeout(15000)
    manager.set_viewport_size({"width": 366, "height": 824})
    manager.route("https://i.ytimg.com/**", lambda route: route.abort())
    manager.goto(manager_url)
    manager.locator("article.paused").wait_for()
    click("设置")
    assert manager.locator("#directory").input_value() == str(folder)
    click("任务")
    print("PASS Edge restart, paused job and custom directory restored")
    click("继续")
    manager.locator("article.running").wait_for()
    manager.locator("article.running").wait_for(state="detached")
    assert list(folder.glob("测试-test0000002-640x360.*"))
    print("PASS resume, persisted settings, template")
    submit(2)
    page.get_by_text("仍要下载").wait_for()
    print("PASS duplicate prompt")
    submit(4)
    manager.locator("article.failed").wait_for()
    (out / "retry").touch()
    click("重试")
    manager.locator("article.running").wait_for()
    manager.locator("article.running").wait_for(state="detached")
    assert list(folder.glob("测试-test0000004-640x360.*"))
    print("PASS retry")
    click("历史")
    manager.screenshot(path="tests/manager.png")
    click("清除已完成和已取消记录")
    manager.get_by_text("还没有下载记录").wait_for()
    assert list(folder.glob("测试-test0000004-640x360.*"))
    print("PASS history clear leaves files")
    c.close()
    for result in folder.glob("测试-test000000[24]-640x360.*"):
        result.unlink()
    folder.rmdir()


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    server, _ = fixtures(tmp)
    try:
        run(Path(tmp), p)
    finally:
        server.shutdown()
