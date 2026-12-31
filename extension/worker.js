importScripts("route.js");
const host = "app.tubedock.edge";
const defaults = {
  parallel: 2,
  lanes: 4,
  directory: "~/Downloads/TubeDock",
  pattern: "{title} [{id}]",
};
const manager = chrome.runtime.getURL("manager.html");
// sender.url can remain the document's original URL across pushState navigations.
async function currentPage(req, sender) {
  const matches = (route) =>
    route &&
    (["playlist", "batch"].includes(req.action)
      ? req.list && route.list === req.list && (route.listOnly || route.id)
      : req.id && route.id === req.id);
  for (let i = 0; i < 3; i++) {
    const tab = await chrome.tabs.get(sender.tab.id);
    if (matches(tubeRoute(tab.url))) return;
    const current = await chrome.tabs
      .sendMessage(
        sender.tab.id,
        { action: "route" },
        sender.documentId ? { documentId: sender.documentId } : { frameId: 0 },
      )
      .catch(() => null);
    if (matches(current)) return;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw Error("页面已切换，请在当前视频上重新点击下载。");
}
function openPanel(windowId) {
  return chrome.sidePanel
    .open({ windowId })
    .catch(() => chrome.tabs.create({ url: manager }));
}
chrome.action.onClicked.addListener((tab) => openPanel(tab.windowId));
const ports = new Map();
let jobs = [],
  prefs = { ...defaults };
function log(j, line) {
  j.log = [
    ...(j.log || []),
    new Date().toLocaleTimeString("zh-CN") + "  " + line,
  ].slice(-24);
}
let saveChain = Promise.resolve();
function persist() {
  const count = jobs.filter((j) => j.state === "running").length;
  chrome.action.setBadgeText({
    text: count
      ? String(count)
      : jobs.some((j) => j.state === "failed")
        ? "!"
        : "",
  });
  chrome.action.setBadgeBackgroundColor({
    color: count ? "#116656" : "#ab4b26",
  });
  const snap = structuredClone({ jobs, prefs });
  saveChain = saveChain
    .catch(() => {})
    .then(() => chrome.storage.local.set(snap));
  return saveChain;
}
async function attach(task, guest = false) {
  const { useSession = true } = await chrome.storage.local.get("useSession");
  if (useSession && !guest) {
    const records = await chrome.cookies.getAll({
      url: "https://www.youtube.com/",
    });
    const scoped = records.filter(
      (c) =>
        [".youtube.com", "www.youtube.com", "youtube.com"].includes(c.domain) &&
        c.path === "/" &&
        !c.partitionKey,
    );
    if (scoped.some((c) => c.name === "LOGIN_INFO"))
      task.session = scoped.map(({ name, value, domain }) => ({
        name,
        value,
        domain,
      }));
  }
  return task;
}
function native(task, progress = () => {}) {
  return new Promise((resolve) => {
    const port = chrome.runtime.connectNative(host);
    if (task.uid && ["quick", "save"].includes(task.action))
      ports.set(task.uid, port);
    let done = false;
    port.onMessage.addListener((m) => {
      if (m.done) {
        done = true;
        resolve(m);
        port.disconnect();
      } else progress(m);
    });
    port.onDisconnect.addListener(() => {
      const error = chrome.runtime.lastError?.message;
      if (!done)
        resolve({
          error: "本机进程中断 · " + (error || "连接关闭") + "，请从断点重试。",
        });
    });
    port.postMessage(task);
  });
}
async function discard(j) {
  const response = await native({
    action: "discard",
    uid: j.uid,
    directory: j.directory,
  });
  if (response.error) throw Error(response.error);
}
async function run(j) {
  try {
    const task = await attach(
      {
        ...j.req,
        uid: j.uid,
        pattern: j.pattern,
        directory: j.directory,
        lanes: prefs.lanes,
      },
      j.guest,
    );
    if (j.stop) return;
    const m = await native(task, (msg) => {
      const { event, ...rest } = msg;
      if (event) log(j, event);
      if (!j.stop) Object.assign(j, rest);
      void persist();
    });
    if (m.result) {
      j.result = m.result;
      Object.assign(j, {
        state: "done",
        status: "已保存 · " + m.result.method,
        value: 1,
        stop: null,
      });
    } else if (!j.stop) throw Error(m.error);
  } catch (e) {
    j.state = "failed";
    j.status = e.message;
  } finally {
    ports.delete(j.uid);
    if (j.stop) {
      if (j.stop === "cancel") {
        try {
          await discard(j);
          j.state = "cancelled";
          j.status = "已取消";
        } catch (e) {
          j.state = "failed";
          j.status = e.message;
        }
      } else {
        j.state = "paused";
        j.status = "已暂停 · 保留断点";
      }
    }
    j.stop = null;
    j.speed = 0;
    j.eta = null;
    j.updated = Date.now();
    log(j, j.status);
    await persist();
    pump();
  }
}
function pump() {
  let capacity =
    prefs.parallel - jobs.filter((j) => j.state === "running").length;
  for (const j of jobs) {
    if (capacity <= 0) break;
    if (j.state !== "queued") continue;
    capacity--;
    Object.assign(j, {
      state: "running",
      status: "正在连接本机引擎",
      speed: 0,
      eta: null,
      stop: null,
    });
    log(j, "开始任务 · " + prefs.lanes + " 路上限");
    void run(j);
  }
  void persist();
}
const ready = (async () => {
  const saved = await chrome.storage.local.get(["jobs", "prefs"]);
  prefs = { ...defaults, ...saved.prefs };
  jobs = saved.jobs || [];
  for (const j of jobs)
    if (j.state === "running") {
      Object.assign(j, {
        state: "paused",
        stop: null,
        status: "上次运行中断，可继续",
        speed: 0,
        eta: null,
      });
      log(j, j.status);
    }
  pump();
})();
function enqueue(req, sender) {
  const { action, id, mode, preset, video, audios, options, height } = req;
  const args = { action, id, mode, preset, video, audios, options, height };
  const signature = JSON.stringify(args);
  const prev = jobs.findLast(
    (j) => j.signature === signature && j.state !== "cancelled",
  );
  if (prev && (prev.state !== "done" || !req.repeat)) {
    if (prev.state === "done")
      return { duplicate: true, error: "同样的下载已完成，是否再保存一份？" };
    return { job: prev, existing: true };
  }
  const j = {
    uid: crypto.randomUUID(),
    req: args,
    signature,
    guest: !!sender.tab.incognito,
    title: (req.title || id).slice(0, 180),
    state: "queued",
    status: "等待下载",
    created: Date.now(),
    value: 0,
    directory: prefs.directory,
    pattern: prefs.pattern,
  };
  jobs.push(j);
  return { job: j };
}
async function manage(r) {
  const j = jobs.find((x) => x.uid === r.uid);
  if (["engineInfo", "engineUpdate", "engineReset"].includes(r.action)) {
    return native({ action: r.action });
  }
  if (r.action === "settings") {
    const p = r.prefs;
    if (
      ![1, 2, 3, 4].includes(p.parallel) ||
      ![1, 2, 4, 6, 8].includes(p.lanes) ||
      !p.pattern.trim() ||
      p.pattern.length > 110
    )
      throw Error("请检查并发数和命名模板。");
    const result = await native({ action: "validate", directory: p.directory });
    if (result.error) throw Error(result.error);
    prefs = {
      parallel: p.parallel,
      lanes: p.lanes,
      pattern: p.pattern,
      directory: p.directory || defaults.directory,
    };
  } else if (r.action === "clear") {
    jobs = jobs.filter((j) => !["done", "cancelled"].includes(j.state));
  } else if (r.action === "reveal") {
    return native({
      action: "reveal",
      directory: j?.directory || prefs.directory,
      file: j?.result?.files?.[0],
    });
  } else if (!j) throw Error("记录已更新，请重试。");
  else if (["pause", "cancel"].includes(r.action) && j.state === "running") {
    j.stop = r.action;
    j.status = r.action === "pause" ? "正在暂停…" : "正在取消…";
    ports.get(j.uid)?.postMessage({ action: j.stop });
  } else if (r.action === "pause" && j.state === "queued") {
    j.state = "paused";
    j.status = "已暂停";
  } else if (r.action === "resume" && ["failed", "paused"].includes(j.state)) {
    j.state = "queued";
    j.status = "等待续传";
  } else if (
    r.action === "cancel" &&
    ["failed", "paused", "queued"].includes(j.state)
  ) {
    j.state = "cancelled";
    j.status = "已取消";
    try {
      await discard(j);
    } catch (e) {
      j.state = "failed";
      j.status = e.message;
    }
  } else if (r.action === "remove" && ["done", "cancelled"].includes(j.state)) {
    jobs = jobs.filter((x) => x !== j);
  }
  pump();
  await saveChain;
  return { ok: true };
}
chrome.runtime.onMessage.addListener((req, sender, reply) => {
  const admin = sender.url === manager;
  if (
    !admin &&
    (!sender.tab || sender.frameId !== 0 || !tubeRoute(sender.url))
  ) {
    reply({ error: "请在 YouTube 主页面使用下载按钮。" });
    return;
  }
  if (!admin && req.action === "panel") {
    openPanel(sender.tab.windowId).then(() => reply({ ok: true }));
    return true;
  }
  (async () => {
    await ready;
    if (admin) return manage(req);
    await currentPage(req, sender);
    if (req.action === "playlist") {
      const r = await native(
        await attach(
          { action: "playlist", list: req.list, page: req.page },
          sender.tab.incognito,
        ),
      );
      if (r.result) {
        const key = "page:" + sender.tab.id + ":" + req.list;
        await chrome.storage.session.set({ [key]: r.result.items });
      }
      return r;
    }
    if (req.action === "batch") {
      const key = "page:" + sender.tab.id + ":" + req.list;
      const rows = (await chrome.storage.session.get(key))[key] || [];
      const selected = new Set(req.selected);
      const entries = rows.filter((row) => selected.has(row.id));
      if (
        !entries.length ||
        entries.length > 50 ||
        ![0, 4320, 2160, 1440, 1080, 720, 480, 360].includes(req.height) ||
        !["smart", "mp4", "hevc", "auto", "mkv"].includes(req.preset)
      )
        throw Error("选择已过期，请重新读取当前页。");
      let added = 0;
      for (const row of entries) {
        const r = enqueue(
          {
            id: row.id,
            title: row.title,
            action: "quick",
            mode: "full",
            preset: req.preset,
            height: req.height || undefined,
          },
          sender,
        );
        if (r.job && !r.existing) added++;
      }
      pump();
      await saveChain;
      return { added, skipped: entries.length - added };
    }
    if (["quick", "save"].includes(req.action)) {
      const result = enqueue(req, sender);
      if (result.job && !result.existing) {
        pump();
        await saveChain;
      }
      return result;
    }
    if (["inspect", "benchmark"].includes(req.action))
      return native(
        await attach(
          { action: req.action, id: req.id, video: req.video },
          sender.tab.incognito,
        ),
        (msg) =>
          chrome.tabs
            .sendMessage(sender.tab.id, {
              ...msg,
              action: "status",
              id: req.id,
            })
            .catch(() => {}),
      );
    throw Error("不支持的操作");
  })().then(reply, (e) => reply({ error: e.message }));
  return true;
});
