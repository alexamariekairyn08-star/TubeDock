// Used in both the isolated content script and the background service worker.
function tubeRoute(href) {
  try {
    const u = new URL(href);
    if (u.origin !== "https://www.youtube.com") return null;
    const video =
      u.pathname === "/watch"
        ? u.searchParams.get("v")
        : u.pathname.match(/^\/shorts\/([\w-]{11})\/?$/)?.[1];
    const list = u.searchParams.get("list");
    const playlist = list && /^[\w-]{2,128}$/.test(list) ? list : "";
    return {
      id: video && /^[\w-]{11}$/.test(video) ? video : "",
      list: playlist,
      listOnly: u.pathname === "/playlist" && !!playlist,
      short: u.pathname.startsWith("/shorts/"),
    };
  } catch {
    return null;
  }
}
