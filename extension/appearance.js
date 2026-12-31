// Isolated extension contexts only. No extra site permissions.
function bindAppearance(elements, picker) {
  function apply(value) {
    const theme = ["light", "dark"].includes(value) ? value : "system";
    for (const node of elements) node.dataset.theme = theme;
    if (picker) picker.value = theme;
  }
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && changes.appearance) apply(changes.appearance.newValue);
  });
  chrome.storage.local.get("appearance").then(x => apply(x.appearance));
  if (picker) picker.onchange = () => {
    apply(picker.value);
    chrome.storage.local.set({appearance: picker.value});
  };
}

function videoPoster(id) {
  const img = document.createElement("img");
  img.alt = "";
  img.className = "poster";
  img.referrerPolicy = "no-referrer";
  img.loading = "lazy";
  img.onerror = () => { img.hidden = true; };
  if (/^[\w-]{11}$/.test(id || "")) img.src = "https://i.ytimg.com/vi/" + id + "/mqdefault.jpg";
  else img.hidden = true;
  return img;
}
