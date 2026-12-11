// Copy buttons and the app picker on the install page. Pages work without this; it only adds convenience.
document.querySelectorAll(".copy").forEach(btn => btn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(btn.previousElementSibling.innerText);
  btn.textContent = "Copied"; setTimeout(() => (btn.textContent = "Copy"), 1500);
}));
const tabs = [...document.querySelectorAll('[role="tab"]')];
const select = t => tabs.forEach(x => {
  const on = x === t;
  x.setAttribute("aria-selected", on); x.tabIndex = on ? 0 : -1;
  document.getElementById(x.getAttribute("aria-controls")).hidden = !on;
  if (on) history.replaceState(null, "", "#" + x.id.slice(2));
});
tabs.forEach((t, i) => {
  t.addEventListener("click", () => select(t));
  t.addEventListener("keydown", e => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (d) { const n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus(); }
  });
});
// A link such as install.html#codex opens that app's tab.
const fromHash = tabs.find(t => t.id === "t-" + location.hash.slice(1));
if (fromHash) select(fromHash);
