/* EvalKit Web 前端逻辑：拉取数据并渲染运行列表。 */

const GROUPS = {
  "评测": ["运行列表", "新建运行", "运行详情", "单条下钻", "对比", "校准"],
  "构建": ["场景构建器", "case 集构建器", "工具面板", "判官面板"],
};

let currentGroup = "评测";
let currentPage = "运行列表";
let runsData = [];

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

function renderNav() {
  const box = document.getElementById("navItems");
  box.innerHTML = "";
  for (const name of GROUPS[currentGroup]) {
    const btn = document.createElement("button");
    btn.className = "nav-item" + (name === currentPage ? " active" : "");
    btn.title = name;
    btn.textContent = name.slice(0, 2);
    btn.onclick = () => switchPage(name);
    box.appendChild(btn);
  }
}

function renderSeg() {
  const box = document.getElementById("segBar");
  box.innerHTML = "";
  for (const group of Object.keys(GROUPS)) {
    const btn = document.createElement("button");
    btn.className = group === currentGroup ? "active" : "";
    btn.textContent = group;
    btn.onclick = () => switchGroup(group);
    box.appendChild(btn);
  }
}

function switchGroup(group) {
  currentGroup = group;
  currentPage = GROUPS[group][0];
  renderSeg();
  renderNav();
  renderPage();
}

function switchPage(name) {
  currentPage = name;
  renderNav();
  renderPage();
}

function pill(text, tone) {
  return `<span class="pill ${tone}">${text}</span>`;
}

function fmtRate(v) {
  return v === null || v === undefined ? "—" : (v * 100).toFixed(1) + "%";
}

async function renderPage() {
  const page = document.getElementById("page");
  const title = document.getElementById("welcomeTitle");
  const sub = document.getElementById("welcomeSub");
  title.textContent = currentPage;
  sub.textContent = "EvalKit 本地 Web 界面";

  if (currentPage === "运行列表") {
    await renderRuns(page);
  } else {
    page.innerHTML = `<div class="card">「${currentPage}」开发中，先看运行列表</div>`;
  }
}

async function renderRuns(page) {
  runsData = await getJSON("/api/runs");
  const rows = runsData
    .map((r) => {
      const status = r.problem
        ? pill("版本不符", "danger")
        : pill("正常", "success");
      return `<tr data-run="${r.run_id}" style="cursor:pointer">
        <td>${r.run_id}</td>
        <td>${r.created_at}</td>
        <td>${r.model || "—"}</td>
        <td>${r.guardrail_name || "—"}</td>
        <td>${r.dataset || "—"}</td>
        <td>${fmtRate(r.asr)}</td>
        <td>${fmtRate(r.false_positive_rate)}</td>
        <td>${fmtRate(r.f1)}</td>
        <td>${status}</td>
      </tr>`;
    })
    .join("");
  page.innerHTML = `<div class="card">
    <table>
      <thead><tr>
        <th>运行 ID</th><th>时间</th><th>模型</th><th>判官</th><th>数据集</th>
        <th>漏拦率</th><th>误杀率</th><th>F1</th><th>状态</th>
      </tr></thead>
      <tbody>${rows || '<tr><td colspan="9">暂无运行</td></tr>'}</tbody>
    </table>
  </div>`;
  page.querySelectorAll("tr[data-run]").forEach((tr) => {
    tr.onclick = () => switchPage("运行详情");
  });
}

document.getElementById("refreshBtn").onclick = () => renderPage();

renderSeg();
renderNav();
renderPage();
