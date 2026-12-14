"use strict";

const $ = id => document.getElementById(id);
const question = $("question");
let data, busy = false, selected = null, noticeTimer;

// Text from JSON, customers and models is always inserted as text.
function el(tag, cls = "", text = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
}

function icon(name, cls = "") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  const use = document.createElementNS(ns, "use");
  svg.setAttribute("class", cls);
  svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", "#" + name);
  svg.append(use);
  return svg;
}

function button(label, cls, action) {
  const b = el("button", cls, label);
  b.addEventListener("click", action);
  return b;
}

function notify(message) {
  clearTimeout(noticeTimer);
  $("notice").textContent = message;
  $("notice").hidden = false;
  noticeTimer = setTimeout(() => { $("notice").hidden = true; }, 3700);
}

function tab(name) {
  for (const key of ["log", "data"]) {
    $(key + "-tab").setAttribute("aria-pressed", String(key === name));
    $(key + "-view").hidden = key !== name;
  }
  $("reload").hidden = name !== "data";
}

function setDraft(text) {
  question.value = text;
  question.focus();
  question.scrollIntoView({block: "nearest"});
  updateControls();
}

function detail(title, object, prompt) {
  $("detail-title").textContent = title;
  const body = $("detail-body");
  body.replaceChildren(el("pre", "", JSON.stringify(object, null, 2)));
  if (prompt) {
    const ask = button("Điền câu hỏi", "primary", () => {
      $("detail").close();
      setDraft(prompt);
    });
    ask.append(icon("up-right"));
    body.append(ask);
  }
  $("detail").showModal();
}

function showItem(type, id) {
  const item = data[type][id];
  const prompt = type === "orders"
    ? "Đơn " + id + " của mình, số điện thoại " + item.phone + ", giao đến đâu rồi?"
    : "Shop còn bao nhiêu sản phẩm " + item.product + " (mã " + id + ")?";
  detail((type === "orders" ? "Đơn hàng " : "Sản phẩm ") + id, {[id]: item}, prompt);
}

function record(type, id, item) {
  const order = type === "orders";
  const row = button("", "record", () => showItem(type, id));
  const picture = el("span", "unit " + (order ? "" : id));
  picture.append(icon(order ? "parcel" : (["ST01", "BG02", "BM03"].includes(id) ? id : "parcel"), "product"));
  const info = el("span", "record-info");
  info.append(el("strong", "", order ? id : item.product),
    el("small", "", order ? item.product + " × " + item.quantity : id));
  const color = order ? ({"Đang giao": "shipping", "Đang đóng gói": "packing"}[item.status] || "")
                      : (item.available ? "" : "empty");
  const status = order ? item.status : (item.available ? "Còn " + item.available : "Hết hàng");
  row.append(picture, info, el("span", "badge " + color, status), icon("right"));
  return row;
}

const normalize = text => text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f\s]/g, "").replaceAll("đ", "d");

function renderData() {
  if (!data) return;
  const dst = $("data");
  dst.replaceChildren();
  const filter = normalize($("filter").value);
  for (const [key, title, symbol] of [["orders", "Đơn hàng", "order"], ["inventory", "Tồn kho", "warehouse"]]) {
    const rows = Object.entries(data[key]).filter(([id, item]) =>
      normalize(id + " " + Object.values(item).join(" ")).includes(filter));
    if (!rows.length) continue;
    const group = el("section", "group");
    const heading = el("h3");
    const json = button("{ } JSON", "raw", () => detail(key + ".json", data[key]));
    json.setAttribute("aria-label", "Xem " + key + ".json");
    heading.append(icon(symbol), title, el("span", "count", rows.length), json);
    const list = el("div", "records");
    for (const [id, item] of rows) list.append(record(key, id, item));
    group.append(heading, list);
    dst.append(group);
  }
  if (!dst.children.length) dst.append(el("p", "explain center", "Không tìm thấy dữ liệu phù hợp."));
}

async function loadData() {
  $("reload").disabled = true;
  try {
    const response = await fetch("/api/data");
    const obj = await response.json();
    if (!response.ok) throw new Error(obj.error);
    if (!data) {
      $("mode").value = obj.mode;
      $("budget").value = obj.budget;
    } else notify("Đã tải lại dữ liệu từ hai tệp JSON.");
    data = obj;
    const model = $("mode").options[0];
    model.textContent = "FIT-AI · " + data.model;
    model.disabled = !data.configured;
    if (!data.configured) {
      $("mode").value = "offline";
      model.textContent = data.offlineOnly ? "FIT-AI đã tắt" : "FIT-AI chưa có khóa";
    }
    renderData();
  } catch (err) {
    data = null;
    $("data").replaceChildren(el("p", "explain", err.message + " Hãy kiểm tra máy chủ rồi bấm tải lại."));
  } finally {
    $("reload").disabled = false;
    updateControls();
  }
}

function updateControls() {
  $("submit").disabled = busy || !data || !question.value.trim();
  $("reset").disabled = busy;
  $("mode").disabled = $("budget").disabled = busy || !data;
  $("mode-picker").classList.toggle("local", $("mode").value === "offline");
}

for (let steps = 1; steps <= 16; steps++) $("budget").add(new Option(steps + " bước", steps));
$("filter").oninput = renderData;
$("mode").onchange = updateControls;
$("dismiss").onclick = () => $("detail").close();
$("reload").onclick = loadData;
$("data-tab").onclick = () => tab("data");
$("log-tab").onclick = () => tab("log");
question.oninput = updateControls;
for (const suggestion of document.querySelectorAll("[data-ask]")) {
  suggestion.onclick = () => setDraft(suggestion.dataset.ask);
}

function renderAnswer(answer, container) {
  container.replaceChildren();
  for (const part of answer.split(/(\*\*[^*\n]+\*\*)/g)) {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      container.append(el("strong", "", part.slice(2, -2)));
    } else container.append(part);
  }
}

function beginTurn(request) {
  const row = el("article", "turn");
  const customer = el("p", "customer", request.question);
  const model = request.mode === "offline" ? "Mô phỏng offline" : data.model;
  const byline = el("div", "byline");
  const logo = el("img");
  logo.src = "/logo.svg";
  logo.alt = "";
  byline.append(logo, el("strong", "", "Mực Mây"), el("small", "", model));
  const message = el("p", "answer waiting", "Đang phân loại câu hỏi…");
  const actions = el("div", "actions");
  row.append(customer, byline, message, actions);
  $("welcome").hidden = true;
  $("messages").append(row);
  $("history").scrollTop = $("history").scrollHeight;
  return {request, model, row, message, actions, events: [], source: data};
}

async function streamChat(request, receive) {
  const response = await fetch("/api/chat", {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error((await response.json()).error);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const {done, value} = await reader.read();
    if (done) throw new Error("Kết nối đã đóng trước khi agent trả lời.");
    const lines = (buffer + value).split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      if (!line.trim()) continue;
      const event = JSON.parse(line);
      if (event.type === "error") throw new Error(event.error);
      receive(event);
      if (event.type === "done") return;
    }
  }
}

$("composer").onsubmit = async event => {
  event.preventDefault();
  if (busy || !data || !question.value.trim()) return;
  const request = {
    question: question.value.trim(), mode: $("mode").value, budget: Number($("budget").value),
  };
  busy = true;
  question.value = "";
  updateControls();
  const turn = beginTurn(request);
  try {
    await streamChat(request, item => {
      turn.events.push(item);
      if (item.type === "done") {
        turn.result = item;
        renderAnswer(item.answer, turn.message);
      } else {
        turn.message.textContent = item.type === "intent" ? "Đang xử lý yêu cầu…"
          : "Đã chạy bước " + item.step + " · " + item.name + "…";
      }
    });
  } catch (err) {
    turn.error = err.message === "Failed to fetch" ? "Không kết nối được máy chủ. Hãy kiểm tra lại giao diện web." : err.message;
    turn.message.textContent = turn.error;
    turn.message.classList.add("failure");
  } finally {
    busy = false;
    turn.message.classList.remove("waiting");
    const retry = button("Dùng lại câu hỏi", "", () => setDraft(request.question));
    retry.prepend(icon("return"));
    turn.actions.append(retry);
    $("history").scrollTop = $("history").scrollHeight;
    updateControls();
  }
};

question.onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("composer").requestSubmit();
  }
};
$("reset").onclick = () => {
  $("messages").replaceChildren();
  $("welcome").hidden = false;
  $("filter").value = "";
  renderData();
  tab("data");
  setDraft("");
};
loadData();
