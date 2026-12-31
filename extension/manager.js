const $ = (id) => document.getElementById(id);
bindAppearance([document.documentElement], $("appearance"));
const form = document.querySelector("form");
const labels = {
  running: "下载中",
  paused: "已暂停",
  queued: "等待中",
  done: "已完成",
  cancelled: "已取消",
  failed: "失败",
};
const modes = {
  assets: "字幕与封面",
  audio: "仅音频",
  video: "仅视频",
  full: "完整视频",
};
let page = "queue",
  jobs = [],
  prefs = {},
  openLogs = new Set();
const speed = (n) => (n / 1_000_000).toFixed(2);
const size = (n) =>
  n >= 1_000_000_000
    ? (n / 1_000_000_000).toFixed(2) + " GB"
    : (n / 1_000_000).toFixed(1) + " MB";
function el(tag, text, cls) {
  const n = document.createElement(tag);
  n.textContent = text || "";
  if (cls) n.className = cls;
  return n;
}
async function action(action, uid, extra = {}) {
  $("message").textContent = "";
  try {
    const r = await chrome.runtime.sendMessage({ action, uid, ...extra });
    if (!r || r.error) throw Error(r?.error || "管理器未响应");
    if (action === "settings") $("message").textContent = "设置已保存";
  } catch (e) {
    $("message").textContent = e.message;
  }
}
function card(j) {
  const n = el("article", "", j.state);
  const item = el("div", "", "item");
  const preview = el("div", "", "preview");
  preview.append(videoPoster(j.req.id));
  const body = el("div", "", "info");
  item.append(preview,body);
  n.append(item);
  const title = el("h2", j.title);
  title.title = j.title;
  const state = el("span", labels[j.state], "state");
  const status = j.status || "";
  const processing = j.state === "running" && /正在处理|正在校验|正在合并|转码/.test(status);
  if (processing) state.textContent = "处理中";
  const subtitle = el("div","","subtitle");
  subtitle.append(el("small", [j.quality, j.req.mode === "full" ? "" : modes[j.req.mode],
    j.req.preset === "smart" ? "智能 MP4" : j.req.preset === "auto" ? "原始编码" : j.req.preset.toUpperCase()].filter(Boolean).join(" · ")),state);
  body.append(title,subtitle);
  const transferring = ["running","paused","failed"].includes(j.state);
  if (transferring) {
    const p = el("progress");
    p.ariaLabel = j.title + (processing ? " 处理进度" : " 下载进度");
    if (j.value != null) p.value = j.value;
    if (j.state === "running" || j.value != null) body.append(p);
    if (!processing && j.total && j.value != null) {
      const metrics = el("div","","row metrics");
      metrics.append(el("small",Math.floor(100*j.value)+"% · "+size(j.bytes||0)+" / "+size(j.total)),
        el("small",j.speed ? speed(j.speed)+" MB/s":""));
      n.append(metrics);
    }
  }
  if (status && status !== labels[j.state]) n.append(el("p",[
    status, j.speed && j.lanes ? j.lanes+" 路上限" : "",
    j.eta ? "约 "+Math.floor(j.eta/60)+" 分 "+j.eta%60+" 秒" : ""
  ].filter(Boolean).join(" · ")));
  if (["done","cancelled"].includes(j.state)) n.append(el("small",new Date(j.created).toLocaleString("zh-CN")));
  for (const file of j.result?.files || []) n.append(el("p",file));
  const controls = el("div", "", "controls");
  function button(text, key, cls) {
    const b = el("button", text, cls);
    if (key === "pause" || key === "cancel") {
      b.textContent = key === "pause" ? "Ⅱ" : "×";
      b.title = b.ariaLabel = text;
      b.className = "round";
    }
    b.disabled = !!j.stop;
    b.onclick = () => action(key, j.uid);
    controls.append(b);
  }
  if (["running", "queued"].includes(j.state)) button("暂停", "pause");
  if (["failed", "paused"].includes(j.state))
    button(j.state === "failed" ? "重试" : "继续", "resume", "primary");
  if (j.state === "done") button("在访达显示", "reveal");
  if (["done", "cancelled"].includes(j.state)) button("移除记录", "remove");
  else button("取消", "cancel");
  (["running","queued"].includes(j.state) ? item : n).append(controls);
  if (j.log?.length) {
    const d = el("details");
    d.open = openLogs.has(j.uid);
    d.ontoggle = () => {
      if (d.isConnected) d.open ? openLogs.add(j.uid) : openLogs.delete(j.uid);
    };
    d.append(el("summary", "传输记录"), el("pre", j.log.join("\n")));
    n.append(d);
  }
  return n;
}
function render() {
  const active = jobs.filter((j) => j.state === "running");
  $("rate").textContent = speed(active.reduce((a, j) => a + (j.speed || 0), 0));
  $("counts").textContent =
    active.length +
    " 个运行 · " +
    jobs.filter((j) => j.state === "queued").length +
    " 个等待\n每项最多 " +
    (prefs.lanes || 4) +
    " 路";
  $("summary").hidden = page !== "queue" || active.length < 2;
  const history = page === "history";
  $("tasks").hidden = page === "settings";
  form.hidden = !$("tasks").hidden;
  for (const b of document.querySelectorAll("nav button"))
    b.setAttribute("aria-pressed", String(b.id === page));
  const list = jobs.filter(
    (j) => history === ["done", "cancelled"].includes(j.state),
  );
  if (history) list.reverse();
  $("clear").hidden = !history || !list.length;
  $("list").replaceChildren(
    ...(list.length
      ? list.map(card)
      : [
          el(
            "div",
            history
              ? "还没有下载记录"
              : "队列为空\n从 YouTube 播放页点击「下载」添加任务",
            "empty",
          ),
        ]),
  );
}
function setPrefs(p) {
  for (const k of ["directory", "pattern", "lanes", "parallel"])
    $(k).value = p[k];
  preview();
}
function preview() {
  document.querySelector("output").textContent =
    "示例  " +
    $("pattern").value.replace(
      /\{([a-z]+)\}/g,
      (m, k) =>
        ({
          title: "海岸日出",
          id: "YouTube_ID",
          channel: "影像",
          quality: "3840x2160",
          mode: "full",
          date: "20261231",
        })[k] || m,
    ) +
    ".mp4";
}
$("pattern").oninput = preview;
for (const b of document.querySelectorAll("nav button"))
  b.onclick = () => {
    page = b.id;
    $("message").textContent = "";
    if (page === "settings") {
      setPrefs(prefs);
      void engineAction("engineInfo");
    }
    render();
  };
form.onsubmit = (e) => {
  e.preventDefault();
  action("settings", null, {
    prefs: {
      directory: $("directory").value.trim(),
      pattern: $("pattern").value.trim(),
      lanes: +$("lanes").value,
      parallel: +$("parallel").value,
    },
  });
};
$("folder").onclick = () => action("reveal");
$("clear").onclick = () => action("clear");
$("reset").onclick = () =>
  setPrefs({
    directory: "~/Downloads/TubeDock",
    pattern: "{title} [{id}]",
    parallel: 2,
    lanes: 4,
  });
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== "local") return;
  if (changes.jobs) jobs = changes.jobs.newValue;
  if (changes.prefs) prefs = changes.prefs.newValue;
  render();
});
chrome.storage.local.get(["jobs", "prefs"]).then((x) => {
  jobs = x.jobs || [];
  prefs = x.prefs || {
    parallel: 2,
    lanes: 4,
    pattern: "{title} [{id}]",
    directory: "~/Downloads/TubeDock",
  };
  render();
});

let maintaining = false;
async function engineAction(action) {
  if (maintaining) return;
  maintaining = true;
  $("upgrade").disabled = $("rollback").disabled = true;
  $("engine").textContent =
    action === "engineUpdate"
      ? "正在检查新版本，请保持侧栏打开…"
      : "正在读取版本…";
  try {
    async function run(action) {
      const r = await chrome.runtime.sendMessage({ action });
      if (!r?.result) throw Error(r?.error || "引擎未响应");
      return r.result;
    }
    let r = await run(action);
    if (action === "engineReset") r = await run("engineInfo");
    $("engine").textContent =
      "yt-dlp " +
      r.version +
      (r.custom ? " · 独立版本" : " · 随附版本") +
      (action === "engineUpdate" ? " · 已检查更新" : "");
    $("rollback").hidden = !r.custom;
  } catch (e) {
    $("engine").textContent = e.message;
  } finally {
    maintaining = false;
    $("upgrade").disabled = $("rollback").disabled = false;
  }
}
$("upgrade").onclick = () => engineAction("engineUpdate");
$("rollback").onclick = () => engineAction("engineReset");
