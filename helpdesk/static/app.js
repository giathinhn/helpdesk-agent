"use strict";

const $ = id => document.getElementById(id);
const question = $("question");
let data, busy = false, checking = false, selected = null, noticeTimer;
let context = {};

function setContext(next) {
  context = next;
  question.placeholder = next.pending ? "Nhập số điện thoại đặt hàng…" : "Hỏi về đơn hàng, tồn kho…";
  const parts = [next.order_id, next.sku, next.phone && "•••• " + next.phone.slice(-4), next.status].filter(Boolean);
  $("memory").toggleAttribute("data-active", Boolean(parts.length));
  $("memory").textContent = parts.length ? "Đang nhớ · " + parts.join(" · ") : "Enter để gửi · Shift + Enter để xuống dòng";
}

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
  for (const key of ["log", "data", "checks"]) {
    $(key + "-tab").setAttribute("aria-pressed", String(key === name));
    $(key + "-view").hidden = key !== name;
  }
  $("reload").hidden = name !== "data";
}

function setDraft(text) {
  $("inspector").classList.remove("expanded");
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

const orderIcons = new Map([
  ["Đang giao", "delivery_truck"], ["Đã giao", "check_mark_button"], ["Đang đóng gói", "package"],
]);
const productIcons = new Map([["ST01", "notebook"], ["BG02", "pen"], ["BM03", "bookmark"]]);

function record(type, id, item) {
  const order = type === "orders";
  const row = button("", "record", () => showItem(type, id));
  const image = (order ? orderIcons.get(item.status) : productIcons.get(id)) || "package";
  const picture = el("span", "unit " + image);
  const thumbnail = el("img");
  thumbnail.src = "/fluent/" + image + ".png";
  thumbnail.alt = "";
  picture.append(thumbnail);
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
    $("check-mode").options[1].disabled = !data.configured;
    if (!data.configured) $("check-mode").value = "offline";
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
  $("run-checks").disabled = !data || (busy && !checking);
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
$("checks-tab").onclick = () => tab("checks");
function inspect(name) {
  tab(name);
  $("inspector").classList.add("expanded");
}
$("quick-data").onclick = () => inspect("data");
$("quick-log").onclick = () => inspect("log");
$("quick-checks").onclick = () => inspect("checks");
$("back-chat").onclick = () => $("inspector").classList.remove("expanded");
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
  byline.append(logo, el("strong", "", "Helpdesk Agent"), el("small", "", model));
  const message = el("p", "answer waiting", "Đang phân loại câu hỏi…");
  const actions = el("div", "actions");
  row.append(customer, byline, message, actions);
  $("welcome").hidden = true;
  $("messages").append(row);
  $("history").scrollTop = $("history").scrollHeight;
  return {request, model, row, message, actions, events: [], source: data};
}

function showLog(turn) {
  selected?.row.classList.remove("selected");
  selected = turn;
  turn?.row.classList.add("selected");
  tab(turn ? "log" : "data");
  renderLog();
  $("log-view").scrollTop = 0;
}

const reasons = {
  final: "Đã trả lời", repeat: "Chặn lặp", budget: "Hết bước", invalid_tool: "Tool không hợp lệ",
  missing_phone: "Cần số điện thoại",
  unsupported_filter: "Cần đổi bộ lọc",
  invalid_args: "Sai tham số", missing_id: "Thiếu mã đơn", missing_sku: "Thiếu SKU",
  empty_reply: "Phản hồi trống", unverified: "Chưa xác minh",
};

function eventBlock(title, subtitle) {
  const block = el("section", "event");
  block.append(el("strong", "", title), el("small", "", subtitle));
  return block;
}

function jsonBlock(title, object) {
  const details = el("details");
  details.append(el("summary", "", title), el("pre", "", JSON.stringify(object, null, 2)));
  return details;
}

function comparison(match) {
  const status = el("span", "inline comparison" + (match ? "" : " failure"),
    match ? "Kết quả tool khớp dữ liệu" : "Tool trả dữ liệu khác bản đã tải");
  if (match) status.prepend(icon("check"));
  return status;
}

function toolBlock(event, source) {
  const order = event.name === "track_order";
  if (order && event.result?.count !== undefined) {
    const phone = event.args.phone;
    const status = event.args.status;
    const ids = Object.keys(source.orders).filter(id => source.orders[id].phone === phone
      && (!status || source.orders[id].status === status));
    const count = event.result.count;
    const block = eventBlock("Bước " + event.step + (event.args.list_orders ? " · Danh sách đơn" : " · Đếm đơn hàng"),
      "track_order · Số điện thoại kết thúc bằng " + phone.slice(-4));
    const rows = event.result.orders;
    const match = !event.args.list_orders || (rows?.length === ids.length &&
      ids.every(id => rows.some(row => row.order_id === id && row.status === source.orders[id].status)));
    block.append(el("p", "observation", count + " đơn hàng" + (status ? " · " + status : "")), comparison(match && count === ids.length),
      jsonBlock("Mã đơn đối chiếu", ids),
      jsonBlock("Tham số và kết quả", {args: event.args, result: event.result}));
    return block;
  }
  const id = order ? event.args.order_id : (event.args.sku || event.result?.sku);
  const block = eventBlock("Bước " + event.step + " · " + (order ? "Tra đơn hàng" : "Tra tồn kho"),
    event.name + " · " + (id || "Tìm theo tên"));
  if (event.type === "blocked") {
    block.append(el("p", "failure", "Đã chặn lần gọi trùng thứ ba trước khi thực thi."));
  } else {
    const original = (order ? source.orders : source.inventory)[id];
    const result = event.result;
    const info = result.error || (order ? result.status + " · " + result.sku + " × " + result.quantity
      : result.product + " · " + (result.available === 0 ? "Hết hàng (0)" : "Còn " + result.available));
    block.append(el("p", "observation", info));
    if (original) {
      // Compare the actual tool observation with the file as loaded for this turn.
      const keys = order ? ["status", "product", "sku", "quantity"] : ["product", "available"];
      const match = keys.every(key => result[key] === original[key]);
      if (!result.error) block.append(comparison(match));
      block.append(jsonBlock("Dữ liệu gốc · " + id, {[id]: original}));
    } else if (id) block.append(el("small", "", "Không có mã này trong dữ liệu đã tải."));
  }
  block.append(jsonBlock("Tham số và kết quả", {args: event.args, result: event.result}));
  return block;
}

function renderLog(keepDetails = false) {
  const dst = $("log-view");
  const turn = selected;
  if (!turn) {
    dst.replaceChildren(el("p", "explain center", "Gửi một câu hỏi để xem ý định, từng lần gọi tool và lý do dừng."));
    return;
  }
  const last = turn.result;
  const status = last ? reasons[last.stop] : (turn.error ? "Lỗi" : "Đang chạy");
  const top = el("div", "log-title");
  top.append(el("strong", "", turn.model));
  if (last) {
    const time = last.ms < 1000 ? last.ms + " ms" : (last.ms / 1000).toLocaleString("vi", {maximumFractionDigits: 2}) + " giây";
    top.append(el("small", "", last.steps + "/" + turn.request.budget + " bước · " + time));
  }
  top.append(el("span", "badge " + (last?.stop === "final" ? "" : "warning"), status));
  const stats = el("div", "metrics");
  if (last) {
    const tools = turn.events.filter(item => item.type === "tool").length;
    const tokens = last.total_tokens == null ? "Chưa rõ" : last.total_tokens.toLocaleString("vi");
    for (const [label, value] of [["Gọi API", last.api_calls], ["Token", tokens], ["Gọi tool", tools]]) {
      const metric = el("div");
      metric.append(el("small", "", label), el("strong", "", value));
      stats.append(metric);
    }
  }
  const timeline = el("div", "timeline");
  for (const item of turn.events) {
    if (item.type === "intent") {
      const block = eventBlock("Phân loại ý định", "Pydantic · " + item.intent.intent);
      block.append(el("pre", "", JSON.stringify(item.intent, null, 2)));
      timeline.append(block);
    } else if (item.type === "done") {
      const block = eventBlock("Kết thúc · " + status, "stop_reason · " + item.stop);
      if (item.stop !== "final") block.append(el("p", "", item.answer));
      timeline.append(block);
    } else timeline.append(toolBlock(item, turn.source));
  }
  if (turn.error) timeline.append(eventBlock("Không thể hoàn tất", turn.error));
  if (!last && !turn.error) timeline.append(el("p", "waiting", "Đang chờ " + turn.model + "…"));
  if (keepDetails) {
    const old = dst.querySelectorAll("details");
    timeline.querySelectorAll("details").forEach((d, i) => { d.open = !!old[i]?.open; });
  }
  dst.replaceChildren(top, stats, el("p", "log-question", turn.request.question), timeline);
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
    context,
  };
  busy = true;
  question.value = "";
  updateControls();
  const turn = beginTurn(request);
  showLog(turn);
  try {
    await streamChat(request, item => {
      turn.events.push(item);
      if (item.type === "done") {
        turn.result = item;
        setContext(item.context);
        renderAnswer(item.answer, turn.message);
      } else {
        turn.message.textContent = item.type === "intent" ? "Đang xử lý yêu cầu…"
          : "Đã chạy bước " + item.step + " · " + item.name + "…";
      }
      if (selected === turn) renderLog(true);
    });
  } catch (err) {
    turn.error = err.message === "Failed to fetch" ? "Không kết nối được máy chủ. Hãy kiểm tra lại giao diện web." : err.message;
    turn.message.textContent = turn.error;
    turn.message.classList.add("failure");
    if (selected === turn) renderLog();
  } finally {
    busy = false;
    turn.message.classList.remove("waiting");
    const retry = button("Dùng lại câu hỏi", "", () => {
      setContext(request.context);
      setDraft(request.question);
    });
    retry.prepend(icon("return"));
    const log = button(turn.result ? "Xem " + turn.result.steps + " bước" : "Xem nhật ký", "inspect", () => {
      showLog(turn);
      if (matchMedia("(max-width: 790px)").matches) inspect("log");
    });
    log.prepend(icon("pulse"));
    turn.actions.append(log, retry);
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
  setContext({});
  $("messages").replaceChildren();
  $("welcome").hidden = false;
  $("filter").value = "";
  renderData();
  showLog(null);
  setDraft("");
};
showLog(null);
loadData();
