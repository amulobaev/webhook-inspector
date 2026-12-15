"use strict";

const byId = id => document.getElementById(id);
const endpoint = location.origin + "/hook/demo";
const tabs = document.querySelectorAll("[data-section]");
let requests = [];
let selectedId = null;
let section = "body";
let raw = false;
let connected = false;
let noticeTimer;
let pendingTestId;

function showTestRequest() {
  if (!pendingTestId) return;
  const item = requests.find(request => request.id === pendingTestId);
  if (!item) return;
  pendingTestId = null;
  byId("filter").value = "";
  byId("list").scrollTop = 0;
  select(item);
}

function inform(message) {
  const box = byId("notice");
  box.textContent = message;
  box.hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { box.hidden = true; }, 2500);
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    inform("Copied to clipboard");
  } catch {
    inform("Clipboard unavailable. Select the text to copy it.");
  }
}

function theme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  byId("theme").setAttribute("aria-pressed", dark);
  byId("theme").querySelector("use").setAttribute("href", dark ? "#sun" : "#moon");
}

function element(tag, style, text) {
  const node = document.createElement(tag);
  node.className = style;
  node.textContent = text;
  return node;
}

function selected() {
  return requests.find(item => item.id === selectedId);
}

function select(item) {
  selectedId = item?.id;
  raw = false;
  section = "body";
  renderDetails();
}

function renderList() {
  const term = byId("filter").value.trim().toLowerCase();
  const matches = requests.filter(r => (r.method + " " + r.path).toLowerCase().includes(term));
  const list = byId("list");
  byId("count").textContent = term ? matches.length + "/" + requests.length : requests.length;
  byId("clear").disabled = !connected || !requests.length;
  byId("empty").hidden = matches.length > 0;
  byId("empty").textContent = term ? "No matching requests" : "No requests yet";
  const rows = matches.map(item => {
    const row = element("button", "request", "");
    row.setAttribute("aria-pressed", item.id === selectedId);
    row.title = item.path;
    const badge = element("span", "badge", item.method);
    badge.dataset.method = item.method;
    row.append(badge, element("span", "route", item.path),
      element("time", "", item.timestamp.slice(11, 19)),
      element("span", "source", item.client));
    row.addEventListener("click", () => {
      select(item);
      list.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", false);
      row.setAttribute("aria-pressed", true);
    });
    return row;
  });
  list.replaceChildren(...rows);
}

function renderBody(item) {
  const pre = byId("payload");
  const pretty = item.is_json && !raw;
  byId("format").textContent = item.is_json ? "JSON" : item.body_raw ? "Text" : "Empty body";
  byId("copy-body").disabled = !item.body_raw;
  byId("raw").hidden = !item.is_json;
  byId("raw").setAttribute("aria-pressed", raw);
  byId("raw").textContent = raw ? "Pretty" : "Raw";
  pre.textContent = item.body_raw;
  if (!pretty) return;

  // Keep the original text available for large payloads and exact numeric values.
  const text = JSON.stringify(item.body_parsed, null, 2);
  if (text.length > 64000) {
    pre.textContent = text;
    return;
  }
  const tokens = /"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?(?:e[+-]?\d+)?|true|false|null/g;
  const fragment = document.createDocumentFragment();
  let start = 0;
  for (const match of text.matchAll(tokens)) {
    const value = match[0];
    const end = match.index + value.length;
    const kind = text[end] === ":" ? "key" : value.startsWith('"') ? "string" : "literal";
    fragment.append(text.slice(start, match.index), element("span", kind, value));
    start = end;
  }
  fragment.append(text.slice(start));
  pre.replaceChildren(fragment);
}

function renderDetails() {
  const item = selected();
  byId("intro").hidden = !!item;
  byId("details").hidden = !item;
  if (!item) {
    for (const id of ["payload", "fields", "path", "client", "time"]) byId(id).replaceChildren();
    return;
  }
  byId("method").textContent = item.method;
  byId("method").dataset.method = item.method;
  byId("path").textContent = item.path;
  byId("time").textContent = item.timestamp.slice(0, 19).replace("T", " ") + " UTC";
  byId("client").textContent = item.client;
  byId("size").textContent = item.body_size + " B";
  byId("headers-count").textContent = Object.keys(item.headers).length;
  byId("query-count").textContent = Object.keys(item.query).length;
  tabs.forEach(tab => tab.setAttribute("aria-pressed", tab.dataset.section === section));
  byId("body").hidden = section !== "body";
  const fields = byId("fields");
  fields.hidden = section === "body";
  if (section === "body") {
    renderBody(item);
  } else {
    fields.replaceChildren();
    for (const [name, value] of Object.entries(item[section])) {
      fields.append(element("dt", "", name), element("dd", "", value));
    }
    if (!fields.childElementCount) fields.textContent = "No query parameters";
  }
}

function connectionStatus(live, label) {
  connected = live;
  byId("status").textContent = label;
  byId("status").classList.toggle("live", live);
  byId("test").disabled = !live;
  byId("clear").disabled = !live || !requests.length;
}

function connect() {
  const protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(protocol + "//" + location.host + "/ws");
  socket.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.type === "history") {
      requests = message.requests;
      connectionStatus(true, "Live");
    } else if (message.type === "new_request") {
      requests.unshift(message.request);
      if (requests.length > 100) requests.pop();
    }
    showTestRequest();
    if (!selected()) select(requests[0]);
    renderList();
  };
  socket.onclose = () => {
    connectionStatus(false, "Reconnecting");
    setTimeout(connect, 2000);
  };
}

byId("url").textContent = endpoint;
byId("copy-url").onclick = () => copy(endpoint);
byId("copy-body").onclick = () => copy(selected().body_raw);
byId("filter").oninput = renderList;
byId("raw").onclick = () => {
  raw = !raw;
  renderBody(selected());
};
tabs.forEach(tab => {
  tab.onclick = () => {
    section = tab.dataset.section;
    renderDetails();
  };
});

byId("clear").onclick = async () => {
  if (!confirm("Clear the entire request history for all viewers?")) return;
  try {
    const response = await fetch("/api/requests", { method: "DELETE" });
    if (!response.ok) throw new Error();
    byId("filter").value = "";
    renderList();
  } catch {
    inform("Could not clear history. Check your connection.");
  }
};

byId("test").onclick = async () => {
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event: "order.paid", order: { id: "ORD-1042", total: 49.95, currency: "USD" }, test: true }),
    });
    if (!response.ok) throw new Error();
    pendingTestId = (await response.json()).id;
    showTestRequest();
    renderList();
    inform("Test request sent");
  } catch {
    inform("Could not send test request");
  }
};

theme(localStorage.getItem("theme") === "dark");
byId("theme").onclick = () => {
  theme(document.documentElement.dataset.theme !== "dark");
  localStorage.setItem("theme", document.documentElement.dataset.theme);
};
connect();
