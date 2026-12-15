"use strict";

// Dùng đúng API của khung chat, không thay đổi tin nhắn hoặc ngữ cảnh của khách.
const scenarios = [
  ["Đếm đơn theo trạng thái", [
    ["Tôi có bao nhiêu đơn đã giao?", "số điện thoại", [], "missing_phone"],
    ["Số điện thoại đặt hàng của mình là 0900000001", "0 đơn hàng đã giao", ["track_order"]],
  ]],
  ["Nhớ sản phẩm vừa tra", [
    ["Đơn MM1001 giao đến đâu rồi?", "MM1001 · Đang giao", ["track_order"]],
    ["Món đó còn hàng không?", "ST01) còn 12 sản phẩm", ["check_stock"]],
  ]],
  ["Nhiều mã đơn", [
    ["Tra hai đơn MM1001 và MM1002", ["MM1001 · Đang giao", "MM1002 · Đã giao"], ["track_order", "track_order"]],
  ]],
  ["Tìm theo tên", [
    ["Bút gel xanh còn hàng không?", "BG02) còn 8 sản phẩm", ["check_stock"]],
  ]],
  ["Mua lại món đã hết hàng", [
    ["Mình muốn mua lại món trong đơn MM1002, còn hàng không?", "BM03) hiện đã hết hàng", ["track_order", "check_stock"]],
  ]],
  ["Đối chiếu số điện thoại", [
    ["Tra đơn MM1001, số điện thoại 0900000002", "Không tìm thấy đơn phù hợp", ["track_order"]],
  ]],
  ["Danh sách đơn của khách", [
    ["Liệt kê các đơn đang đóng gói của số 0900000003", "MM1003 · Đang đóng gói", ["track_order"]],
  ]],
  ["Giới hạn một bước", [
    ["Tra đơn MM1002", "hết ngân sách", ["track_order"], "budget", 1],
  ]],
];

let stopChecks = false;

function renderChecks() {
  $("cases").replaceChildren();
  $("check-status").textContent = scenarios.length + " kịch bản · 8 bước, trừ bài giới hạn bước";
  return scenarios.map(([name, questions]) => {
    const row = el("details", "case");
    const head = el("summary");
    const badge = el("span", "badge count", "Chưa chạy");
    head.append(el("strong", "", name), badge);
    row.append(head);
    const turns = questions.map(([text, expected, tools, stop = "final", budget = 8]) => {
      const box = el("div", "check-turn");
      const phrases = [expected].flat();
      box.append(el("p", "", text), el("small", "", "Mong đợi · " + phrases.join(" và ") +
        " · " + (tools.join(" → ") || "không gọi tool")));
      row.append(box);
      return {text, phrases, tools, stop, budget, box};
    });
    $("cases").append(row);
    return {row, turns, badge};
  });
}

async function checkTurn(spec, previous, mode) {
  const request = {question: spec.text, mode, budget: spec.budget, context: previous};
  const model = mode === "fitai" ? data.model : "Mô phỏng offline";
  const turn = {request, source: data, model, events: [], row: spec.box};
  await streamChat(request, event => turn.events.push(event));
  const last = turn.result = turn.events.at(-1);
  const tools = turn.events.filter(event => event.type === "tool").map(event => event.name);
  const ok = last.stop === spec.stop && tools.join() === spec.tools.join() &&
    spec.phrases.every(part => last.answer.includes(part));
  const log = button("Nhật ký · " + last.ms.toLocaleString("vi") + " ms", "inspect", () => showLog(turn));
  log.prepend(icon("pulse"));
  spec.box.append(el("p", ok ? "observation" : "failure", last.answer), log);
  return {ok, context: last.context};
}

$("run-checks").onclick = async () => {
  if (checking) {
    stopChecks = true;
    $("run-checks").textContent = "Đang dừng…";
    return;
  }
  const mode = $("check-mode").value;
  const cases = renderChecks();
  let done = 0, passed = 0;
  checking = busy = true;
  stopChecks = false;
  updateControls();
  $("check-mode").disabled = $("reload").disabled = true;
  $("run-checks").textContent = "Dừng";
  const progress = () => {
    $("check-status").textContent = (mode === "fitai" ? data.model : "Offline") + " · " +
      done + "/" + cases.length + " đã chạy · " + passed + " đạt · " + (done - passed) + " lỗi";
  };
  progress();
  try {
    for (const test of cases) {
      if (stopChecks) break;
      test.badge.textContent = "Đang chạy";
      let previous = {}, ok = true;
      try {
        for (const spec of test.turns) {
          const result = await checkTurn(spec, previous, mode);
          previous = result.context;
          if (!result.ok) { ok = false; break; }
        }
      } catch (err) {
        ok = false;
        test.row.append(el("p", "failure", err.message));
        stopChecks = true;
      }
      if (ok) passed++;
      done++;
      test.row.open = !ok;
      test.badge.className = ok ? "badge" : "badge warning";
      test.badge.textContent = ok ? "Đạt" : "Lỗi";
      progress();
    }
  } finally {
    if (done < cases.length) $("check-status").textContent += " · Đã dừng";
    checking = busy = $("check-mode").disabled = $("reload").disabled = false;
    $("run-checks").textContent = "Chạy lại";
    updateControls();
  }
};
renderChecks();
