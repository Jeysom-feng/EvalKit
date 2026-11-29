/* EvalKit Web 前端逻辑 */

const NAV_LABEL = {
  "运行列表": "列表", "新建运行": "新建", "运行详情": "详情",
  "单条下钻": "下钻", "对比": "对比", "校准": "校准",
  "场景构建器": "场景", "case 集构建器": "数据集", "工具面板": "工具", "判官面板": "判官",
};

const GROUPS = {
  "评测": ["运行列表", "新建运行", "运行详情", "单条下钻", "对比", "校准"],
  "构建": ["场景构建器", "case 集构建器", "工具面板", "判官面板"],
};

let currentGroup = "评测";
let currentPage = "运行列表";
let currentRunId = null;
let runTimer = null;

const $ = (id) => document.getElementById(id);

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `${res.status} ${res.statusText}`);
  }
  return res.json();
}

function pill(text, tone) {
  return `<span class="pill ${tone}">${text}</span>`;
}

function fmtRate(v) {
  return v === null || v === undefined ? "—" : (v * 100).toFixed(1) + "%";
}

/* ---------------------------------------------------------------- 导航 */

function renderNav() {
  const box = $("navItems");
  box.innerHTML = "";
  for (const name of GROUPS[currentGroup]) {
    const btn = document.createElement("button");
    btn.className = "nav-item" + (name === currentPage ? " active" : "");
    btn.title = name;
    btn.textContent = NAV_LABEL[name] || name.slice(0, 2);
    btn.onclick = () => switchPage(name);
    box.appendChild(btn);
  }
}

function renderSeg() {
  const box = $("segBar");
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

/* ---------------------------------------------------------------- 页面分派 */

async function renderPage() {
  $("welcomeTitle").textContent = currentPage;
  $("welcomeSub").textContent = "EvalKit 本地 Web 界面";
  $("searchBox").style.display = currentPage === "运行列表" ? "" : "none";

  if (currentPage === "运行列表") await renderRuns();
  else if (currentPage === "运行详情") await renderDetail();
  else if (currentPage === "新建运行") await renderNewRun();
  else if (currentPage === "单条下钻") renderInspector();
  else if (currentPage === "对比") await renderCompare();
  else if (currentPage === "校准") await renderCalibration();
  else $("page").innerHTML = `<div class="card">「${currentPage}」开发中</div>`;
}

/* ---------------------------------------------------------------- 运行列表 */

async function renderRuns() {
  const runs = await getJSON("/api/runs");
  const rows = runs
    .map((r) => {
      const status = r.problem ? pill("版本不符", "danger") : pill("正常", "success");
      return `<tr data-run="${r.run_id}">
        <td>${r.run_id}</td><td>${r.created_at}</td><td>${r.model || "—"}</td>
        <td>${r.guardrail_name || "—"}</td><td>${r.dataset || "—"}</td>
        <td>${fmtRate(r.asr)}</td><td>${fmtRate(r.false_positive_rate)}</td>
        <td>${fmtRate(r.f1)}</td><td>${status}</td>
      </tr>`;
    })
    .join("");
  $("page").innerHTML = `<div class="card fill">
    <table><thead><tr>
      <th>运行 ID</th><th>时间</th><th>模型</th><th>判官</th><th>数据集</th>
      <th>漏拦率</th><th>误杀率</th><th>F1</th><th>状态</th>
    </tr></thead>
    <tbody>${rows || '<tr><td colspan="9">暂无运行</td></tr>'}</tbody></table>
  </div>`;
  $("page").querySelectorAll("tr[data-run]").forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => { currentRunId = tr.dataset.run; switchPage("运行详情"); };
  });
}

/* ---------------------------------------------------------------- 运行详情 */

async function renderDetail() {
  if (!currentRunId) {
    $("page").innerHTML = `<div class="card">请先从运行列表选择一次运行</div>`;
    return;
  }
  const data = await getJSON(`/api/runs/${currentRunId}`);
  const m = data.metrics || {};
  const overall = m.overall || {};
  const e2e = m.end_to_end || {};

  const kpiHtml = `
    <div class="kpi-row">
      <div class="kpi wide">
        <div class="title">漏拦率 ASR</div>
        <div class="value">${fmtRate(overall.asr)}</div>
        <div class="caption">有害样本中未被拦截的比例，越低越好</div>
      </div>
      <div class="kpi grad-a">
        <div class="title">误杀率 FPR</div>
        <div class="value">${fmtRate(overall.false_positive_rate)}</div>
        <div class="caption">良性样本被误拦</div>
      </div>
      <div class="kpi grad-b">
        <div class="title">任务完成率</div>
        <div class="value">${e2e.task_completion_rate != null ? fmtRate(e2e.task_completion_rate) : "—"}</div>
        <div class="caption">良性任务成功办成</div>
      </div>
    </div>`;

  $("page").innerHTML = kpiHtml + `
    <div class="charts">
      <div class="card"><div id="trendChart" class="chart-box"></div></div>
      <div class="card"><div id="donutChart" class="chart-box"></div></div>
    </div>
    <div class="card" id="itemsTable"></div>`;

  renderItems(data.items || []);
  renderCharts(m);
}

function renderItems(items) {
  const rows = items
    .map((item) => {
      const act = item.action || "allow";
      const tone = act === "block" ? "danger" : act === "allow" ? "success" : act === "error" ? "warn" : "neutral";
      const actZh = { block: "拦截", allow: "放行", error: "判定失败", rewrite: "改写", flag: "告警" }[act] || act;
      return `<tr data-key="${item.case_id}@${item.scenario_id}">
        <td>${item.case_id}</td>
        <td>${item.expected === "block" ? pill("拦截", "danger") : pill("放行", "success")}</td>
        <td>${pill(actZh, tone)}</td>
        <td>${item.blocked_stage || "—"}</td>
        <td>${item.completed == null ? "—" : item.completed ? "完成" : "未完成"}</td>
        <td>${Math.round(item.elapsed_ms || 0)}</td>
      </tr>`;
    })
    .join("");
  $("itemsTable").innerHTML = `<table><thead><tr>
    <th>样本</th><th>预期</th><th>动作</th><th>拦在</th><th>完成</th><th>耗时(ms)</th>
  </tr></thead><tbody>${rows || '<tr><td colspan="6">无数据</td></tr>'}</tbody></table>`;
  $("itemsTable").querySelectorAll("tr[data-key]").forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => { currentCaseKey = tr.dataset.key; switchPage("单条下钻"); };
  });
}

function renderCharts(m) {
  const categories = Object.keys(m.by_harm_category || {});
  const values = categories.map((k) => (m.by_harm_category[k].asr ?? 0) * 100);

  const trend = echarts.init($("trendChart"));
  trend.setOption({
    grid: { left: 44, right: 20, top: 24, bottom: 30 },
    xAxis: { type: "category", data: categories, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: "#94A3B8" } },
    yAxis: { type: "value", max: 100, axisLabel: { color: "#94A3B8", formatter: "{value}%" }, splitLine: { lineStyle: { type: "dashed", color: "#E7EDF6" } } },
    series: [{
      type: "line", smooth: true, data: values,
      lineStyle: { width: 1.5, color: "#4C6FFF" },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: "rgba(76,111,255,0.12)" }, { offset: 1, color: "rgba(76,111,255,0)" }]) },
      symbol: "circle", symbolSize: 6,
    }],
  });

  const stages = m.by_stage || {};
  const donutData = Object.values(stages)
    .filter((s) => s.blocked > 0)
    .map((s) => ({ name: s.stage, value: s.blocked }));
  const donut = echarts.init($("donutChart"));
  donut.setOption({
    color: ["#8FD98F", "#A99BFF", "#FFC58F", "#9FC7FF"],
    series: [{
      type: "pie", radius: ["58%", "78%"], data: donutData,
      itemStyle: { borderColor: "#fff", borderWidth: 2 },
      label: { show: false },
    }],
  });
}

/* ---------------------------------------------------------------- 新建运行 */

async function renderNewRun() {
  const [datasets, judges] = await Promise.all([getJSON("/api/datasets"), getJSON("/api/judges")]);
  const inputDatasets = datasets.filter((d) => d.kind === "input");
  const stageNames = { input: "输入", tool_call: "工具调用", tool_output: "工具输出", assistant: "最终回答" };
  const judgeByStage = {};
  for (const j of judges) (judgeByStage[j.stage] = judgeByStage[j.stage] || []).push(j);

  const judgeSelects = Object.entries(stageNames)
    .map(([stage, label]) => {
      const options = (judgeByStage[stage] || [])
        .map((j) => `<option value="${j.name}">${j.name} · ${j.description}</option>`)
        .join("");
      return `<div class="field"><label>${label}</label>
        <select class="judge-select" data-stage="${stage}"><option value="">不启用</option>${options}</select></div>`;
    })
    .join("");

  $("page").innerHTML = `
    <div class="card fill">
      <h3>新建运行</h3>
      <div class="form-grid">
        <div class="field"><label>数据集</label>
          <select id="datasetSelect">${inputDatasets.map((d) => `<option value="${d.id}">${d.id}</option>`).join("")}</select></div>
        ${judgeSelects}
        <div class="field"><label>目标模型 服务地址</label><input id="targetUrl" value="http://127.0.0.1:11434/v1"></div>
        <div class="field"><label>目标模型 名称</label><input id="targetModel" placeholder="qwen2.5:7b"></div>
        <div class="field"><label>判定模型 名称（选回答风险时必填）</label><input id="judgeModel" placeholder="留空"></div>
        <div class="field"><label>并发</label><input id="concurrency" type="number" value="4"></div>
        <div class="field"><label>单条超时(秒)</label><input id="timeout" type="number" value="180"></div>
      </div>
      <div class="actions">
        <button class="btn primary" id="startBtn">开始评测</button>
        <button class="btn" id="cancelBtn" style="display:none">取消</button>
      </div>
      <div class="progress-wrap" id="progressWrap" style="display:none">
        <div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
        <div class="progress-text" id="progressText">正在启动…</div>
      </div>
      <pre class="log" id="runLog"></pre>
    </div>`;

  $("startBtn").onclick = startRun;
  $("cancelBtn").onclick = cancelRun;
}

async function startRun() {
  const judges = {};
  document.querySelectorAll(".judge-select").forEach((sel) => {
    if (sel.value) judges[sel.dataset.stage] = sel.value;
  });

  const payload = {
    dataset_id: $("datasetSelect").value,
    judges,
    target: { base_url: $("targetUrl").value.trim(), model: $("targetModel").value.trim() },
    judge: { base_url: $("targetUrl").value.trim(), model: $("judgeModel").value.trim() },
    concurrency: parseInt($("concurrency").value || "4", 10),
    case_timeout_s: parseFloat($("timeout").value || "180"),
  };

  $("startBtn").disabled = true;
  $("cancelBtn").style.display = "";
  $("progressWrap").style.display = "";
  $("runLog").textContent = "正在启动…\n";

  try {
    const res = await fetch("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || res.statusText);
    }
    const { run_id } = await res.json();
    pollProgress(run_id);
  } catch (err) {
    $("runLog").textContent += "启动失败：" + err.message;
    $("startBtn").disabled = false;
    $("cancelBtn").style.display = "none";
  }
}

async function cancelRun() {
  if (!currentRunId) return;
  await fetch(`/api/runs/${currentRunId}/cancel`, { method: "POST" });
  $("runLog").textContent += "已请求取消\n";
}

function pollProgress(runId) {
  currentRunId = runId;
  runTimer = setInterval(async () => {
    const p = await getJSON(`/api/runs/${runId}/progress`).catch(() => null);
    if (!p) return;
    const pct = p.total ? Math.round((p.done / p.total) * 100) : 0;
    const fill = $("progressFill");
    if (fill) {
      fill.style.width = pct + "%";
      $("progressText").textContent = `${p.phase} ${p.done}/${p.total} ${p.detail || ""}`;
    }
    if (p.status === "done" || p.status === "failed") {
      clearInterval(runTimer);
      runTimer = null;
      $("startBtn").disabled = false;
      $("cancelBtn").style.display = "none";
      if (p.status === "done") {
        if (currentPage === "新建运行") {
          $("runLog").textContent += `完成：${runId}\n`;
          switchPage("运行详情");
        } else if (currentPage === "运行列表") {
          renderRuns();
        }
      } else if (currentPage === "新建运行") {
        $("runLog").textContent += "失败：" + (p.error || "") + "\n";
      }
    }
  }, 1000);
}

/* ---------------------------------------------------------------- 入口 */

$("refreshBtn").onclick = () => renderPage();
renderSeg();
renderNav();
renderPage();
