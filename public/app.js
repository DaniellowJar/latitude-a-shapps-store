const $ = (selector) => document.querySelector(selector);
const load = (key) => JSON.parse(localStorage.getItem(key) || "[]");
const save = (key, value) => localStorage.setItem(key, JSON.stringify(value));

let tab = "browse";
let apps = [];
let failed = [];

// Source files are untrusted: only web links are followed, and text is never parsed as HTML.
function link(url, base) {
  try {
    const full = new URL(url, base);
    return ["http:", "https:"].includes(full.protocol) ? full.href : null;
  } catch {
    return null;
  }
}

async function refresh() {
  const sources = [new URL("apps.json", location.href).href, ...load("sources")];
  apps = [];
  failed = [];
  for (const source of sources) {
    try {
      const data = await (await fetch(source, { cache: "no-store" })).json();
      for (const app of data.apps) {
        const url = link(app.url, source);
        if (!url || !app.id || !app.name) continue;
        apps.push({ ...app, url, key: `${source}#${app.id}`, source: data.name || source });
      }
    } catch {
      failed.push(source);
    }
  }
  render();
}

function element(name, text, className) {
  const node = document.createElement(name);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(label, action) {
  const node = element("button", label);
  node.type = "button";
  node.onclick = action;
  return node;
}

function appRow(app) {
  const installed = load("installed");
  const has = installed.includes(app.key);
  const row = element("li");
  const info = element("div", "", "info");
  info.append(
    element("h2", app.name),
    element("p", app.summary),
    element("p", app.description, "detail"),
    element("p", [app.version, app.license, app.source].filter(Boolean).join(" | "), "meta")
  );
  const actions = element("div", "", "actions");
  if (has) {
    const open = element("a", "Open", "primary");
    open.href = app.url;
    actions.append(open);
  }
  actions.append(button(has ? "Remove" : "Install", () => {
    save("installed", has ? installed.filter((key) => key !== app.key) : [...installed, app.key]);
    render();
  }));
  row.append(element("span", app.name[0], "icon"), info, actions);
  return row;
}

function sourceRow(source) {
  const row = element("li");
  const info = element("div", source, "info");
  row.append(info, button("Remove", () => {
    save("sources", load("sources").filter((entry) => entry !== source));
    refresh();
  }));
  return row;
}

function render() {
  const query = $("#search").value.trim().toLowerCase();
  const sources = tab === "sources";
  $("#search").hidden = sources;
  $("#add").hidden = !sources;
  for (const node of document.querySelectorAll("nav button")) {
    node.setAttribute("aria-current", node.dataset.tab === tab ? "page" : "false");
  }
  const installed = load("installed");
  const rows = sources
    ? load("sources").map(sourceRow)
    : apps
        .filter((app) => tab === "browse" || installed.includes(app.key))
        .filter((app) => `${app.name} ${app.summary}`.toLowerCase().includes(query))
        .map(appRow);
  $("#list").replaceChildren(...rows);
  const empty = sources ? "Only the built-in catalog so far." : "No apps here yet.";
  $("#status").textContent = failed.length ? `Could not load: ${failed.join(", ")}` : rows.length ? "" : empty;
}

for (const node of document.querySelectorAll("nav button")) {
  node.onclick = () => { tab = node.dataset.tab; render(); };
}
$("#search").oninput = render;
$("#add").onsubmit = (event) => {
  event.preventDefault();
  const url = link($("#url").value, location.href);
  if (url && !load("sources").includes(url)) save("sources", [...load("sources"), url]);
  $("#url").value = "";
  refresh();
};

refresh();
