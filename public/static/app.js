// Progressive enhancement only: every page works without JavaScript.
document.documentElement.classList.add("js");

// Filters apply as soon as they change. Without JavaScript the Apply button does it.
document.querySelectorAll("form[data-auto]").forEach((form) => {
  form.addEventListener("change", (event) => {
    if (event.target.matches("input[type=search]")) return; // search applies on Enter
    if (!form.reportValidity()) return;
    document.body.classList.add("is-loading");
    form.submit();
  });
});
// Undo the loading state when the browser restores a page from its back/forward cache.
addEventListener("pageshow", () => document.body.classList.remove("is-loading"));

// Mobile navigation.
const toggle = document.querySelector("[data-nav-toggle]");
toggle?.addEventListener("click", () => {
  const open = toggle.getAttribute("aria-expanded") !== "true";
  toggle.setAttribute("aria-expanded", String(open));
  document.body.classList.toggle("nav-open", open);
});

// One shared tooltip for every chart mark that has data-tip (mouse and keyboard).
const tip = document.createElement("div");
tip.className = "tip";
tip.hidden = true;
tip.setAttribute("role", "tooltip");
document.body.append(tip);
function place(x, y) {
  const left = Math.min(x + 14, innerWidth - tip.offsetWidth - 8);
  const top = y - tip.offsetHeight - 12;
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${top < 8 ? y + 18 : top}px`;
}
document.addEventListener("pointermove", (event) => {
  const mark = event.target.closest?.("[data-tip]");
  tip.hidden = !mark;
  if (!mark) return;
  tip.textContent = mark.dataset.tip;
  place(event.clientX, event.clientY);
});
document.addEventListener("focusin", (event) => {
  const mark = event.target.closest?.("[data-tip]");
  tip.hidden = !mark;
  if (!mark) return;
  tip.textContent = mark.dataset.tip;
  const box = mark.getBoundingClientRect();
  place(box.left + box.width / 2, box.top);
});
document.addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

// Toast feedback.
const toast = document.querySelector(".toast");
let toastTimer;
function notify(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, 4000);
}

// CSV export feedback.
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-export]");
  if (!link) return;
  if (link.getAttribute("aria-disabled") === "true") { event.preventDefault(); notify("Nothing to export: no customers match."); return; }
  notify(`Preparing CSV (${link.dataset.export})… your download will start shortly.`);
});

// Print / save as PDF.
document.querySelectorAll("[data-print]").forEach((b) => b.addEventListener("click", () => window.print()));

// Row selection on the customer list.
const bar = document.querySelector("[data-selection]");
if (bar) {
  const boxes = [...document.querySelectorAll("[data-select]")];
  const all = document.querySelector("[data-select-all]");
  const count = bar.querySelector("[data-selection-count]");
  const exportLink = bar.querySelector("[data-export-selected]");
  const update = () => {
    const ids = boxes.filter((b) => b.checked).map((b) => b.value);
    bar.hidden = ids.length === 0;
    count.textContent = `${ids.length} selected`;
    all.checked = ids.length === boxes.length && ids.length > 0;
    all.indeterminate = ids.length > 0 && ids.length < boxes.length;
    const url = new URL(exportLink.dataset.base, location.origin);
    url.searchParams.set("ids", ids.join(","));
    exportLink.href = url.pathname + url.search;
    exportLink.dataset.export = `${ids.length} selected customer${ids.length === 1 ? "" : "s"}`;
    boxes.forEach((b) => b.closest("tr").classList.toggle("is-selected", b.checked));
  };
  boxes.forEach((b) => b.addEventListener("change", update));
  all.addEventListener("change", () => { boxes.forEach((b) => { b.checked = all.checked; }); update(); });
  bar.querySelector("[data-clear-selection]").addEventListener("click", () => {
    boxes.forEach((b) => { b.checked = false; });
    update();
    notify("Selection cleared.");
  });
  exportLink.setAttribute("data-export", "");
  update();
}
