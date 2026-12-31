(() => {
  const el = (tag, cls, text) => {
    const item = document.createElement(tag);
    if (cls) item.className = cls;
    if (text != null) item.textContent = text;
    return item;
  };
  const button = (cls, label, fn) => {
    const b = el("button", cls, label);
    b.type = "button";
    b.onclick = (e) => {
      if (e.isTrusted) fn();
    };
    return b;
  };
  const path = (d) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(svg.namespaceURI, "path");
    p.setAttribute("d", d);
    svg.append(p);
    return svg;
  };
  const arrow = () =>
    path("M12 3v12m-5-5 5 5 5-5M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3");
  function shadow(node) {
    const root = node.attachShadow({ mode: "closed" });
    const style = el("style");
    style.textContent = `
      :host{all:initial;display:inline-flex;font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;color-scheme:light dark;
        --bg:light-dark(#fff,#1c2026);--text:light-dark(#101721,#f6f8fc);--muted:light-dark(#506176,#b4c3d6);
        --line:light-dark(#dce4ee,#343c46);--soft:light-dark(#eef3fa,#252b33);--accent:light-dark(#075ecb,#71beff)}
      *{box-sizing:border-box;font:inherit} [hidden]{display:none!important}
      button,select{border:none;cursor:pointer;color:inherit;background:transparent}
      button:disabled,select:disabled{opacity:.5;cursor:default}
      svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
      .split{display:flex;height:36px;border-radius:24px;overflow:hidden;background:#0561d9;color:white;margin:0 6px;white-space:nowrap}
      .split button,.start{display:flex;align-items:center;justify-content:center;font-weight:600;gap:6px}
      .split button:first-child{padding:0 11px 0 14px}.split button+button{border-left:1px solid #ffffff44;padding:0 8px 0 6px}
      button:hover{filter:brightness(1.09)}.split button:hover{background:#ffffff19}
      dialog{border:1px solid var(--line);padding:0;max-height:min(96vh,820px);width:min(450px,93vw);border-radius:17px;
        margin:auto;color:var(--text);background:var(--bg);box-shadow:0 16px 84px #0003;overflow:auto;overscroll-behavior:contain}
      dialog::backdrop{background:#06131e6e}
      header,footer,.row,.modes,.top{display:flex;align-items:center;justify-content:space-between;gap:8px}
      header{padding:18px 22px 14px;border-bottom:1px solid var(--line)}
      .brand{display:flex;align-items:center;gap:9px;font-size:18px;font-weight:700;letter-spacing:-.5px}
      .brand svg{background:#0561d9;color:white;border-radius:9px;padding:6px;width:30px;height:30px}
      .close{background:var(--soft);border-radius:50%;width:30px;height:30px;font-size:21px;line-height:1}
      main{padding:15px 22px 16px}.title{font-weight:650;font-size:16px;line-height:1.45;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
      small,.note,.meta{font-size:12px;color:var(--muted);overflow-wrap:anywhere}
      .meta{margin:6px 0 17px}.modes{border-radius:11px;background:var(--soft);padding:4px;gap:2px}
      .modes button{flex:1;border-radius:8px;height:33px;font-weight:550;color:var(--muted)}
      .modes button[aria-pressed=true]{background:light-dark(#d4e8ff,#29476a);color:var(--accent)}
      .field{margin-top:16px;display:block}.label,.top{font-weight:600;margin-bottom:7px;font-size:13px}
      select{width:100%;height:41px;border-radius:10px;padding:0 9px;background:var(--bg);border:1px solid var(--line);font-size:13px}
      .tracks{border:1px solid var(--line);border-radius:11px;max-height:148px;overflow:auto}
      .row{padding:9px 11px;cursor:pointer;justify-content:start;gap:10px}
      .row+.row{border-top:1px solid var(--line)}
      .row:has(input:checked){background:light-dark(#eaf3ff,#223c5b)}
      input,progress{accent-color:var(--accent)}input{width:16px;height:16px;flex:none;margin:0}
      .row div{min-width:0}.row small{display:block}.row strong{font-weight:550;overflow-wrap:anywhere}
      .link{color:var(--accent);font-size:12px;padding:0}
      .note{margin-top:7px}.start{background:#0561d9;color:white;border-radius:11px;height:44px;width:100%;font-size:15px}
      .status{margin:14px 0 0;color:var(--accent);overflow-wrap:anywhere;white-space:pre-line;font-size:13px}
      .status.error{color:light-dark(#a43728,#ffa89c)}
      progress{width:100%;display:block;height:8px;margin-top:8px}
      footer{padding:12px 22px 14px;border-top:1px solid var(--line);display:grid;gap:10px;grid-template-columns:1fr}
      footer small{text-align:center}
      details{border-top:1px solid var(--line);margin-top:12px;padding-top:11px}
      details summary{cursor:pointer;font-size:13px;font-weight:600}
      details[open] summary{margin-bottom:9px}
      .entry,.secondary{border:1px solid var(--line);border-radius:9px;width:100%;height:36px;min-width:0;padding:0 9px;background:var(--bg);color:var(--text);margin:4px 0 8px;font-size:13px}
      .secondary{color:var(--accent);font-weight:600;margin:8px 0 0}
      .times{display:flex;align-items:center;gap:10px;margin:10px 0 5px}
      .times input,.times select{flex:1;min-width:0;margin:0}
      details select{margin-top:8px}
      .playlist{max-height:min(41vh,380px)}
      .playlist .row, details .row{font-size:13px;overflow-wrap:anywhere}
      .status+button.start{margin-top:10px}
      button:disabled{opacity:.5;cursor:default}
      :host([data-theme="dark"]){color-scheme:dark}
      :host([data-theme="light"]){color-scheme:light}
      @media(min-height:540px){
        dialog[open]{display:flex;flex-direction:column;overflow:hidden}
        header,footer{flex:none}
        main{min-height:0;overflow:auto;overscroll-behavior:contain}
      }
      .split button[hidden],.row[hidden],main[hidden],footer[hidden]{display:none!important}
      .split button+button{padding:0 10px}
      .jump{font-weight:550;line-height:20px}
      .jumpbar{display:flex;justify-content:space-between;margin:8px 0;gap:8px}
      input[type=checkbox]{cursor:pointer}
      details summary{color:var(--accent)}
      .row span{min-width:0}
      .entry{background:var(--soft)}
      :focus-visible{outline:2px solid var(--accent);outline-offset:1px}
      .hero{display:flex;gap:14px;align-items:flex-start;margin:3px 0 16px}
      .cover{position:relative;width:32%;flex:none;aspect-ratio:16/10;overflow:hidden;border-radius:10px;background:linear-gradient(135deg,#207fe9,#0d376e);display:grid;place-items:center;color:white}
      .cover img{position:absolute;width:100%;height:100%;object-fit:cover}
      .duration{position:absolute;right:5px;bottom:4px;background:#000c;color:white;font-size:12px;border-radius:4px;padding:0 5px}
      .duration:empty{display:none}
      .meta{margin:5px 0 0}.title{overflow-wrap:anywhere;line-height:1.32}
      .close{background:none;color:var(--muted);font-size:24px}.close:hover{background:var(--soft)}
      .brand svg{padding:3px;border-radius:9px;background:linear-gradient(145deg,#30bcff 0%,#0878fa 60%,#0055cd);clip-path:polygon(0 23%,72% 0,100% 14%,100% 79%,27% 100%,0 87%)}
      .pick,.sound>summary{display:flex;align-items:center;gap:10px;position:relative;height:50px;border-bottom:1px solid var(--line);margin:0;font-size:14px;font-weight:600;color:var(--text);cursor:pointer}
      .pick svg,.sound svg{color:var(--muted);stroke-width:1.7}
      .pick select{position:absolute;inset:0;height:100%;width:100%;opacity:0}
      .pick:focus-within{outline:2px solid var(--accent)}
      .pick:hover,.sound>summary:hover{background:var(--soft)}
      .value{flex:1;min-width:0;text-align:right;font-weight:400;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      .pick:after,.sound>summary:after{content:"";width:7px;height:7px;border:solid currentColor;border-width:1.8px 1.8px 0 0;transform:rotate(45deg);margin-right:5px}
      .sound[open]>summary:after{transform:rotate(135deg)}
      .sound,.more{padding:0;border:0;margin:0}
      .more>summary{font-size:14px;padding:13px 0 0}
      .more[open]{padding-bottom:6px}
      .start{gap:9px;height:48px;border-radius:10px;flex-wrap:wrap}
      .estimate{font-size:13px;padding-left:14px;border-left:1px solid #fff7;margin-left:6px;font-weight:500}
      footer .row:has(input:checked){background:none}
      footer .row small{font-size:14px;color:var(--text)}
      footer{padding-top:16px}
      @media(max-width:390px){header,main,footer{padding-inline:13px}.estimate{padding-left:6px;margin:0;font-size:11px}.start{gap:4px;font-size:13px}.hero{gap:9px}.meta{font-size:11px}}
    `;
    root.append(style);
    return root;
  }
  const dock = el("div"),
    modal = el("div");
  dock.id = "tubedock-action";
  const split = el("div", "split");
  const quick = button("", "下载", () => open(true));
  quick.prepend(arrow());
  quick.title = "最高可用画质与原声 · 一键下载";
  const menu = button("", "", () => open(false));
  menu.append(path("m6 9 6 6 6-6"));
  menu.ariaLabel = "选择画质和音轨";
  split.append(quick, menu);
  shadow(dock).append(split);
  const dlg = el("dialog");
  dlg.ariaLabel = "TubeDock 下载设置";
  shadow(modal).append(dlg);
  document.documentElement.append(modal);
  const head = el("header"),
    brand = el("div", "brand", "TubeDock");
  brand.prepend(path("M12 5v14m-6-6 6 6 6-6"));
  const close = button("close", "×", () => dlg.close());
  close.ariaLabel = "关闭";
  const manage = button("link", "下载管理", async () => {
    await chrome.runtime.sendMessage({ action: "panel", id });
    dlg.close();
  });
  manage.style.marginLeft = "auto";
  head.append(brand, manage, close);
  const body = el("main"),
    title = el("div", "title"),
    meta = el("div", "meta"),
    form = el("section");
  const modes = el("div", "modes");
  let mode = "full",
    id = "",
    catalog,
    busy = false,
    generation = 0,
    failed = false;
  const labels = { full: "完整视频", video: "仅视频", audio: "仅音频" };
  for (const [key, label] of Object.entries(labels)) {
    const b = button("", label, () => {
      if (!busy) {
        mode = key;
        syncMode();
      }
    });
    b.dataset.mode = key;
    modes.append(b);
  }
  const field = (name, child, icon) => {
    const block = el("label", "pick");
    child.ariaLabel = name;
    block.append(path(icon), el("span","",name), el("span","value"), child);
    return block;
  };
  const quality = el("select"),
    videoBlock = field("画质", quality, "M3 4h18v16H3z M10 9l5 3-5 3z");
  const audioBlock = el("details", "sound"),
    top = el("div", "top", "音轨"),
    tracks = el("div", "tracks");
  const all = button("link", "全选", () => {
    const set = checks().some((x) => !x.checked);
    for (const t of checks()) t.checked = set;
    update();
  });
  top.append(all);
  const sound = el("summary","","音轨"), language = el("span","value");
  sound.prepend(path("M3 9h4l6-5v16l-6-5H3z M16 8q4 4 0 8 M19 5q7 7 0 14"));
  sound.append(language);
  audioBlock.append(sound, top, tracks);
  const preset = el("select"),
    note = el("div", "note");
  const status = el("div", "status");
  status.setAttribute("role", "status");
  const progress = el("progress");
  progress.ariaLabel = "当前媒体流下载进度";
  progress.hidden = true;
  const outputBlock = field("输出", preset, "M2 4h20v16H2z M6 4v16 M18 4v16 M2 9h4 M2 15h4 M18 9h4 M18 15h4 M6 12h12");
  form.append(modes, videoBlock, audioBlock, outputBlock);
  const test = button("link", "对比单路与 4 路速度", () =>
    send({ action: "benchmark", video: quality.value }),
  );
  test.title = "用同一独立视频流前 24 MB 比较速度，最多产生约 48 MB 流量";

  const again = button("link", "仍要下载", () =>
    send({ ...repeatTask, repeat: true }),
  );
  again.hidden = true;
  const hero = el("div","hero"), coverBox = el("div","cover"), duration = el("span","duration"), caption = el("div");
  caption.append(title,meta);
  hero.append(coverBox,caption);
  body.append(hero, form, status, progress, again);
  const foot = el("footer"),
    start = button("start", "", () => (failed ? open(false) : save()));
  const loginLine = el("label", "row");
  loginLine.style.padding = "0";
  const login = el("input");
  login.type = "checkbox";
  login.checked = true;
  loginLine.title = "仅在点击时将 YouTube 登录会话交给本机引擎";
  loginLine.append(
    login,
    el("small", "", "使用当前登录"),
  );
  chrome.storage.local.get("useSession").then(({ useSession = true }) => {
    login.checked = useSession;
  });
  login.onchange = async (e) => {
    if (!e.isTrusted) return;
    await chrome.storage.local.set({ useSession: login.checked });
    show("设置已保存。重新读取后生效。");
    failed = true;
    update();
  };
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && changes.useSession)
      login.checked = changes.useSession.newValue;
  });
  const target = el("small");
  function targetLabel(p) {
    target.textContent =
      "保存至 " +
      (p?.directory || "~/Downloads/TubeDock") +
      " · 仅下载已获许可的内容";
  }
  chrome.storage.local.get("prefs").then((x) => targetLabel(x.prefs));
  foot.append(loginLine, start, target);
  dlg.append(head, body, foot);
  dlg.addEventListener("keydown", (e) => e.stopPropagation());
  const checks = () => Array.from(tracks.querySelectorAll("input"));
  const selected = () =>
    checks()
      .filter((x) => x.checked)
      .map((x) => x.value);
  const size = (n) =>
    !n
      ? ""
      : n < 1_000_000
        ? Math.ceil(n / 1000) + " KB"
        : n >= 1_000_000_000
          ? (n / 1_000_000_000).toFixed(2) + " GB"
          : (n / 1_000_000).toFixed(1) + " MB";
  function choice(label, checked = false) {
    const row = el("label", "row"),
      input = el("input");
    input.type = "checkbox";
    input.checked = checked;
    row.append(input, el("span", "", label));
    return { row, input };
  }
  function section(name) {
    const d = el("details"),
      summary = el("summary", "", name);
    d.append(summary);
    form.append(d);
    return d;
  }
  function entry(text) {
    const box = el("input", "entry");
    box.type = "text";
    box.placeholder = text;
    box.ariaLabel = text;
    return box;
  }
  function selectBox(name, items) {
    const box = el("select");
    box.ariaLabel = name;
    for (const [value, label] of items) box.add(new Option(label, value));
    return box;
  }
  const files = section("字幕与封面"),
    subs = el("div", "tracks"),
    search = entry("搜索字幕语言，例如 中文、en"),
    subMode = selectBox("字幕处理", [
      ["embed", "内嵌为可切换字幕"],
      ["separate", "另存为 SRT 文件"],
      ["both", "内嵌并另存 SRT"],
    ]),
    cover = choice("保存高清封面 · JPG"),
    only = button("secondary", "只下载所选字幕或封面", () => save(true)),
    subCount = el("div", "note");
  files.append(cover.row, search, subs, subMode, subCount, only);
  const edit = section("截取片段与视频信息"),
    cut = choice("只导出指定片段"),
    from = entry("起点"),
    until = entry("终点"),
    times = el("div", "times"),
    chapters = choice("保留章节", true),
    metadata = choice("写入标题、作者、日期、简介和来源", true),
    chapterSelect = selectBox("选择章节", []),
    scope = el("div", "field");
  times.append(from, el("span", "", "至"), until);
  scope.append(
    chapterSelect,
    times,
    el(
      "small",
      "",
      "输入秒数或 时:分:秒。先下载完整源文件，再在本机裁切并重新编码。",
    ),
  );
  edit.append(cut.row, scope, chapters.row, metadata.row);
  function seconds(s) {
    const v = s.trim();
    if (!/^\d+(?::[0-5]?\d){0,2}(?:\.\d{1,3})?$/.test(v)) return NaN;
    return v.split(":").reduce((a, t) => a * 60 + Number(t), 0);
  }
  const formatTime = (value) => {
    const n = Math.round((value || 0) * 1000) / 1000;
    return (
      [Math.floor(n / 3600), Math.floor((n % 3600) / 60), Math.floor(n % 60)]
        .map((x) => String(x).padStart(2, "0"))
        .join(":") +
      (n % 1
        ? String(Math.round(n * 1000) % 1000)
            .padStart(3, "0")
            .replace(/^/, ".")
        : "")
    );
  };
  const advanced = section("更多选项");
  advanced.className = "more";
  advanced.append(note,test,files,edit);
  const selectedSubs = () =>
    [...subs.querySelectorAll("input:checked")].map((x) => x.value);
  function syncExtras() {
    const count = selectedSubs().length;
    const audio = mode === "audio";
    only.disabled = busy || !(count || cover.input.checked) || count > 20;
    files.firstChild.textContent =
      "字幕与封面" +
      (count ? " · " + count + " 条字幕" : "") +
      (cover.input.checked ? " · JPG" : "");
    subMode.hidden = audio || !count;
    subCount.textContent = !subs.children.length
      ? "此视频没有可用字幕"
      : count > 20
        ? "一次最多选择 20 条字幕"
        : audio
          ? "音频模式会将字幕另存为 SRT。"
          : "可勾选多种语言。单独下载时保存为 SRT。";
    scope.hidden = !cut.input.checked;
    chapters.row.hidden = audio || !catalog?.chapters?.length;
    metadata.row.hidden = audio;
    edit.firstChild.textContent =
      (audio ? "截取音频" : "截取片段与视频信息") +
      (cut.input.checked ? " · 已启用" : "");
  }
  function fillExtras(data) {
    files.open = edit.open = false;
    cover.input.checked = cut.input.checked = false;
    cover.row.hidden = !data.cover;
    chapters.input.checked = metadata.input.checked = true;
    cut.input.disabled = !data.duration;
    from.value = "00:00:00";
    until.value = formatTime(data.duration || 0);
    chapterSelect.replaceChildren(new Option("用章节填入起止时间", ""));
    (data.chapters || []).forEach((c, i) =>
      chapterSelect.add(
        new Option(formatTime(c.start) + "  " + c.title, String(i)),
      ),
    );
    chapterSelect.hidden = !data.chapters?.length;
    search.value = "";
    subMode.value = "embed";
    subs.replaceChildren();
    for (const track of data.captions || []) {
      let local = "";
      try {
        local = langs.of(track.lang.replace(/-orig$/, ""));
      } catch {}
      const item = choice(
        [...new Set([local, track.name, track.lang])]
          .filter(Boolean)
          .join(" · ") + (track.auto ? " · 自动" : " · 人工"),
      );
      item.input.value = track.key;
      subs.append(item.row);
    }
    search.hidden = subs.hidden = !subs.children.length;
    syncExtras();
  }
  search.oninput = () => {
    for (const row of subs.children)
      row.hidden = !row.textContent
        .toLowerCase()
        .includes(search.value.trim().toLowerCase());
  };
  chapterSelect.onchange = () => {
    const c = catalog?.chapters?.[chapterSelect.value];
    if (c) {
      from.value = formatTime(c.start);
      until.value = formatTime(c.end ?? catalog.duration);
    }
  };
  subs.onchange = cover.input.onchange = syncExtras;
  cut.input.onchange = () => {
    if (
      cut.input.checked &&
      mode !== "audio" &&
      ["auto", "mkv"].includes(preset.value)
    )
      preset.value = "smart";
    update();
  };
  function optionsFor(assets) {
    const options = {
      cover: cover.input.checked,
      subs: selectedSubs(),
      embed: !assets && mode !== "audio" && subMode.value !== "separate",
      separate: assets || mode === "audio" || subMode.value !== "embed",
      metadata: !assets && mode !== "audio" && metadata.input.checked,
      chapters: !assets && mode !== "audio" && chapters.input.checked,
    };
    if (options.subs.length > 20) throw Error("一次最多选择 20 条字幕。");
    if (cut.input.checked && (!assets || options.subs.length)) {
      const a = seconds(from.value),
        b = seconds(until.value);
      if (!(a >= 0 && b - a >= 0.1 && b <= catalog.duration + 0.05))
        throw Error("请检查起止时间，至少间隔 0.1 秒，终点不能超出视频时长。");
      if (!assets && mode !== "audio" && ["auto", "mkv"].includes(preset.value))
        throw Error(
          "精确截取需要重新编码，请选择智能 MP4、H.264、HEVC 或 WebM。",
        );
      options.clip = [a, b];
    }
    return options;
  }
  const batch = button("", "批量下载", () => openList(1));
  batch.hidden = true;
  split.append(batch);
  const listing = el("main");
  listing.hidden = true;
  dlg.append(listing);
  const listTitle = el("div", "title"),
    items = el("div", "tracks playlist"),
    listStatus = el("p", "status"),
    nav = el("div", "top"),
    listOptions = el("div", "times"),
    pageText = el("span"),
    prev = button("link", "上一页", () => openList(pageNo - 1)),
    more = button("link", "下一页", () => openList(pageNo + 1)),
    selectAll = button("link", "全选本页", () => {
      const on = itemBoxes().some((x) => !x.checked);
      for (const box of itemBoxes()) box.checked = on;
      countList();
    }),
    listQuality = selectBox("画质上限", [
      ["0", "最高画质"],
      ...[4320, 2160, 1440, 1080, 720, 480, 360].map((x) => [x, x + "p 以内"]),
    ]),
    listFormat = selectBox("批量输出格式", [
      ["smart", "智能 MP4"],
      ["hevc", "MP4 · HEVC"],
      ["mp4", "MP4 · H.264"],
      ["mkv", "MKV"],
      ["auto", "原始编码"],
    ]),
    queueList = button("start", "加入队列", () => submitList());
  let pageNo = 1,
    listKey = "",
    listGeneration = 0,
    routeKey = "";
  nav.append(selectAll, prev, pageText, more);
  listOptions.append(listQuality, listFormat);
  listStatus.setAttribute("role", "status");
  listing.append(
    listTitle,
    el(
      "p",
      "note",
      "每页最多 50 条。按页勾选并加入队列，优先原声音轨，自动跳过相同任务。",
    ),
    nav,
    items,
    listOptions,
    listStatus,
    queueList,
  );
  const itemBoxes = () => [...items.querySelectorAll("input")];
  function countList() {
    const boxes = itemBoxes(),
      n = boxes.filter((x) => x.checked).length;
    selectAll.textContent = n && n === boxes.length ? "取消全选" : "全选本页";
    queueList.disabled = !n;
    queueList.textContent = "加入队列 · " + n + " 条";
  }
  items.onchange = countList;
  async function listRequest(req) {
    const token = ++listGeneration;
    listing.inert = true;
    listStatus.classList.remove("error");
    try {
      const r = await chrome.runtime.sendMessage({ ...req, list: listKey });
      if (token !== listGeneration) return;
      if (!r || r.error) throw Error(r?.error || "后台未响应，请重试。");
      return r;
    } catch (e) {
      if (token === listGeneration) {
        listStatus.classList.add("error");
        listStatus.textContent = e.message;
      }
    } finally {
      if (token === listGeneration) listing.inert = false;
    }
  }
  async function openList(page) {
    place();
    if (!listKey) return;
    watching = null;
    generation++;
    busy = false;
    quick.disabled = false;
    body.hidden = foot.hidden = true;
    listing.hidden = false;
    if (!dlg.open) dlg.showModal();
    dlg.scrollTop = listing.scrollTop = 0;
    items.replaceChildren();
    listTitle.textContent = "播放列表";
    pageText.textContent = "第 " + page + " 页";
    prev.disabled = page <= 1;
    more.disabled = true;
    pageNo = page;
    countList();
    listStatus.textContent = "正在读取播放列表…";
    const response = await listRequest({ action: "playlist", page });
    if (!response) return;
    const data = response.result;
    listTitle.textContent = data.title;
    more.disabled = !data.more;
    for (const item of data.items) {
      const c = choice(item.index + "  " + item.title);
      c.input.value = item.id;
      items.append(c.row);
    }
    listStatus.textContent = data.items.length ? "" : "本页没有可下载的视频。";
    countList();
  }
  async function submitList() {
    place();
    if (!listKey || !dlg.open) return;
    const selected = itemBoxes()
      .filter((x) => x.checked)
      .map((x) => x.value);
    if (!selected.length) return;
    listStatus.textContent = "正在加入队列…";
    const r = await listRequest({
      action: "batch",
      selected,
      height: +listQuality.value,
      preset: listFormat.value,
    });
    if (!r) return;
    listStatus.textContent =
      "已加入 " +
      r.added +
      " 条，跳过 " +
      r.skipped +
      " 条。可在下载管理中查看。";
    for (const box of itemBoxes()) box.checked = false;
    countList();
  }
  function update() {
    syncExtras();
    const ids = new Set([
      ...(mode === "audio" ? [] : [quality.value]),
      ...(mode === "video" ? [] : selected()),
    ]);
    const streams = catalog?.formats.filter((f) => ids.has(f.key)) || [];
    const total =
      streams.length && streams.every((f) => f.size)
        ? size(streams.reduce((s, f) => s + f.size, 0))
        : "";
    all.textContent =
      checks().length === selected().length ? "取消全选" : "全选";
    start.disabled =
      busy ||
      (!failed &&
        (!catalog ||
          (mode !== "audio" && !quality.value) ||
          (mode !== "video" && !selected().length)));
    const v = catalog?.formats.find(f => f.key === quality.value);
    const width = Math.max(v?.w || 0, v?.h || 0);
    const tier = width >= 7680 ? "8K" : width >= 3840 ? "4K" : width >= 2560 ? "2K" : "";
    videoBlock.querySelector(".value").textContent = v ? [tier, v.w && v.h ? v.w+" × "+v.h : v.name, v.fps && v.fps+" fps"].filter(Boolean).join(" · ") : "无可用画质";
    videoBlock.title = quality.selectedOptions[0]?.text || "";
    const chosen = selected();
    const track = catalog?.formats.find(f => f.key === chosen[0]);
    language.textContent = !chosen.length ? "请选择音轨" : chosen.length>1 ? "已选 "+chosen.length+" 条音轨" :
      (tracks.querySelector("input:checked + div strong")?.textContent || "").replace(" · 默认","") + (track ? " · "+(track.a.startsWith("mp4a") ? "AAC" : track.a.toUpperCase()) : "");
    const isAv1 = /^(av01|av1)/i.test(v?.v || "") && catalog?.macAv1 && !cut.input.checked;
    const smartCodec = v?.v?.startsWith("avc") && v.range === "SDR" ? "H.264" : isAv1 ? "原生 AV1" : "HEVC";
    const targetFormat = preset.value === "smart" ? "智能 MP4 · " + smartCodec : preset.selectedOptions[0]?.text || "";
    outputBlock.querySelector(".value").textContent = targetFormat;
    const formatName = ["smart","mp4","hevc"].includes(preset.value) ? "MP4" : preset.value === "auto" ? "" : targetFormat.split(" · ")[0];
    start.replaceChildren(
      arrow(),
      document.createTextNode(
        failed
          ? "重新读取"
          : busy
            ? "处理中…"
            : "下载 " + formatName,
      ),
    );
    if (total && !failed && !busy) start.append(el("span","estimate","源文件约 "+total));
    note.textContent =
      mode === "audio"
        ? "每个选项单独保存一份音频。"
        : {
            auto: "按原编码组合输出 MP4、WebM 或 MKV，可能无法用系统播放器预览。",
            mp4: "必要时转为 H.264 和 AAC，HDR 转为 SDR。",
            hevc: "必要时转为 HEVC 和 AAC，保留兼容轨道。",
            webm: "输出 WebM，可用支持 VP9 或 AV1 的播放器打开。",
            mkv: "输出 MKV，保留原始音视频编码。",
          }[preset.value] || "";
    if (mode !== "audio" && preset.value === "smart") {
      const v = catalog?.formats.find((f) => f.key === quality.value);
      note.textContent =
        "输出 MP4 · " +
        (v?.w ? v.w + " × " + v.h + " · " : "") +
        smartCodec +
        (mode === "full" ? " + AAC" : "") +
        "。" + (isAv1 ? "本机支持 AV1，兼容时原码直封装；必要时仅转音频。" : "兼容轨道直接复制；必要时优先硬件转码。");
    } else if (mode === "audio" && cut.input.checked && preset.value === "auto")
      note.textContent = "精确截取时音频转为 M4A · AAC。";
    if (mode === "full" && selected().length > 1)
      note.textContent += " 多音轨默认播放所选第一条。";
    form.inert = busy;
    quick.disabled = busy;
    login.disabled = busy;
  }
  function syncMode() {
    for (const b of modes.children)
      b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
    videoBlock.hidden = mode === "audio";
    test.hidden = videoBlock.hidden;
    audioBlock.hidden = mode === "video";
    preset.replaceChildren();
    const list =
      mode === "audio"
        ? {
            auto: "原生音频",
            aac: "M4A · AAC",
            opus: "Opus",
            mp3: "MP3",
            flac: "FLAC",
            wav: "WAV",
          }
        : {
            smart: "智能封装 · MP4（Mac 兼容）",
            auto: "原始编码 · 保留源轨道",
            mp4: "MP4 · H.264" + (mode === "full" ? " + AAC" : ""),
            hevc: "MP4 · HEVC" + (mode === "full" ? " + AAC" : ""),
            mkv: "MKV · 保留原编码",
            webm: "WebM · VP9 / AV1",
          };
    for (const [k, v] of Object.entries(list)) preset.add(new Option(v, k));
    update();
  }
  quality.onchange = preset.onchange = tracks.onchange = update;
  const langs = new Intl.DisplayNames(["zh-CN"], { type: "language" });
  function fill(data) {
    catalog = data;
    title.textContent = data.title;
    const vs = data.formats
      .filter((f) => f.video)
      .sort((a, b) => b.w * b.h - a.w * a.h || b.fps - a.fps);
    if (vs.length && !vs[0].nativeSmart) {
      const best = vs[0];
      const i = vs.findIndex(f => f.nativeSmart && f.w === best.w && f.h === best.h && f.fps === best.fps && f.range === best.range);
      if (i > 0) vs.unshift(vs.splice(i, 1)[0]);
    }
    let aud = data.formats.filter((f) => f.audio && !f.video);
    if (!aud.length) aud = data.formats.filter((f) => f.audio);
    aud.sort(
      (a, b) =>
        Number(b.original) - Number(a.original) ||
        Number(b.default) - Number(a.default) ||
        Number(/^(mp4a|aac)/.test(b.a)) - Number(/^(mp4a|aac)/.test(a.a)),
    );
    audioBlock.open = advanced.open = false;
    const t = Math.round(data.duration || 0);
    duration.textContent = t ? Math.floor(t/60)+":"+String(t%60).padStart(2,"0") : "";
    meta.textContent = [

      data.signedIn ? "使用当前登录" : "匿名访问",
      vs.length + " 个视频规格",
      aud.length + " 个音频选项",
    ]
      .filter(Boolean)
      .join("  ·  ");
    quality.replaceChildren();
    tracks.replaceChildren();
    for (const f of vs) {
      const parts = [
        f.w && f.h ? f.w + " × " + f.h : f.name,
        f.fps ? f.fps + " fps" : "",
        f.range !== "SDR" ? f.range : "",
        f.v.split(".")[0].toUpperCase(),
        f.ext.toUpperCase(),
        f.audio ? "带声音" : "",
        f.nativeSmart ? "适合 Mac" : "",
        size(f.size),
      ];
      quality.add(new Option(parts.filter(Boolean).join(" · "), f.key));
    }
    for (const [i, f] of aud.entries()) {
      const row = el("label", "row"),
        box = el("input"),
        text = el("div");
      box.type = "checkbox";
      box.value = f.key;
      box.checked = i === 0;
      let lang = f.lang;
      try {
        lang = lang === "und" ? "未标注语言" : langs.of(lang);
      } catch {}
      const title = [lang, f.original ? "原声" : "", f.default ? "默认" : ""]
        .filter(Boolean)
        .join(" · ");
      text.append(
        el("strong", "", title),
        el(
          "small",
          "",
          [
            f.name,
            f.a.startsWith("mp4a") ? "AAC" : f.a,
            f.rate ? Math.round(f.rate) + " kbps" : "",
            f.channels ? f.channels + " 声道" : "",
            size(f.size),
          ]
            .filter(Boolean)
            .join(" · "),
        ),
      );
      row.append(box, text);
      tracks.append(row);
    }
    fillExtras(data);
    form.hidden = false;
    syncMode();
  }
  function show(msg, error = false, value = null) {
    status.textContent = msg;
    status.classList.toggle("error", error);
    status.hidden = !msg;
    progress.hidden = value == null;
    if (value != null) progress.value = value;
  }
  let watching, repeatTask;
  function display(j) {
    if (!j || !listing.hidden) return;
    const rate = j.speed
      ? " · " +
        (j.speed / 1_000_000).toFixed(2) +
        " MB/s" +
        (j.eta ? " · 约 " + j.eta + " 秒" : "")
      : "";
    const extra = j.result
      ? "\n" + j.result.files.join("\n")
      : ["paused", "failed"].includes(j.state)
        ? " · 请在下载管理中继续或重试"
        : "";
    show(
      j.status + rate + extra,
      j.state === "failed",
      j.state === "running" ? j.value : null,
    );
    if (j.state === "done" && !catalog) foot.hidden = true;
  }
  chrome.storage.onChanged.addListener((c, area) => {
    if (area !== "local") return;
    if (c.prefs) targetLabel(c.prefs.newValue);
    if (watching && c.jobs)
      display(c.jobs.newValue?.find((j) => j.uid === watching));
  });
  async function send(request) {
    watching = null;
    again.hidden = true;
    const token = ++generation;
    busy = true;
    failed = false;
    update();
    show("正在连接 Mac 本机引擎…");
    try {
      const r = await chrome.runtime.sendMessage({
        ...request,
        id,
        title: title.textContent,
      });
      if (token !== generation) return;
      if (r?.duplicate) {
        repeatTask = request;
        again.hidden = false;
        show(r.error);
        return;
      }
      if (!r || r.error)
        throw Error(r?.error || "未收到后台响应，请重新点击下载。");
      if (request.action === "inspect") {
        fill(r.result);
        body.scrollTop = 0;
        show("");
      } else {
        if (r.result?.speeds) {
          const [one, four] = r.result.speeds;
          show(
            "前 24 MB 内同一段数据校验一致 · 单路 " +
              one +
              " MB/s · 并行 " +
              four +
              " MB/s",
          );
        } else {
          watching = r.job.uid;
          display(r.job);
          if (!catalog) foot.hidden = true;
        }
        status.scrollIntoView({ block: "nearest" });
      }
    } catch (e) {
      if (token === generation) {
        failed = true;
        foot.hidden = false;
        show(e.message, true);
        status.scrollIntoView({ block: "nearest" });
      }
    } finally {
      if (token === generation) {
        busy = false;
        update();
      }
    }
  }
  function save(assets = false) {
    place();
    if (busy || !catalog) return;
    try {
      void send({
        action: "save",
        mode: assets ? "assets" : mode,
        preset: assets ? "auto" : preset.value,
        video: assets || mode === "audio" ? null : quality.value,
        audios: assets || mode === "video" ? [] : selected(),
        options: optionsFor(assets),
      });
    } catch (e) {
      show(e.message, true);
      status.scrollIntoView({ block: "nearest" });
    }
  }
  function open(fast) {
    place();
    if (!id) return;
    listing.hidden = true;
    body.hidden = false;
    if (!dlg.open) dlg.showModal();
    dlg.scrollTop = body.scrollTop = 0;
    if (busy) return;
    duration.textContent = "";
    coverBox.replaceChildren(arrow(),videoPoster(id),duration);
    title.textContent =
      document.querySelector("ytd-watch-metadata h1")?.textContent.trim() ||
      document.title;
    meta.textContent = fast ? "最高可用画质 · 优先原声 · 智能 MP4" : "";
    catalog = null;
    form.hidden = true;
    foot.hidden = false;
    mode = "full";
    void send(
      fast
        ? { action: "quick", mode: "full", preset: "smart" }
        : { action: "inspect" },
    );
  }
  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (msg.action === "route") {
      reply(tubeRoute(location.href));
      return;
    }
    if (msg.action === "open") open(false);
    if (msg.action === "status" && busy && msg.id === id)
      show(msg.status, false, msg.value);
  });
  function place() {
    const route = tubeRoute(location.href);
    const next = route?.id || "";
    const signature = [next, route?.list, route?.listOnly, route?.short].join(
      "/",
    );
    if (signature !== routeKey) {
      items.replaceChildren();
      routeKey = signature;
      listKey = route?.list || "";
      listGeneration++;
      listing.inert = false;
      batch.hidden = !listKey;
      quick.hidden = menu.hidden = !next;
      repeatTask = null;
      generation++;
      watching = null;
      again.hidden = true;
      id = next;
      busy = false;
      quick.disabled = false;
      catalog = null;
      dlg.close();
      dock.remove();
    }
    if (!id && !route?.listOnly) return;
    if (!modal.isConnected) document.documentElement.append(modal);
    const bar =
      route.short || route.listOnly
        ? null
        : document.querySelector(
            "ytd-watch-metadata #actions-inner, ytd-watch-metadata #actions, #above-the-fold #actions",
          );
    if (bar && dock.parentNode !== bar) bar.prepend(dock);
    if (!bar && dock.parentNode !== document.documentElement)
      document.documentElement.append(dock);
    if (!bar && dock.parentNode === document.documentElement) {
      dock.style.cssText = "position:fixed;right:20px;bottom:24px;z-index:2000";
    } else if (dock.hasAttribute("style")) dock.removeAttribute("style");
  }
  for (const event of [
    "yt-navigate-finish",
    "yt-page-data-updated",
    "yt-navigate-start",
  ])
    document.addEventListener(event, place);
  window.navigation?.addEventListener("currententrychange", place);
  window.addEventListener("pageshow", place);
  window.addEventListener("popstate", place);
  bindAppearance([dock, modal]);
  setInterval(place, 850);
  place();
})();
