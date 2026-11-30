/* EvalKit Web 前端 */

const EVAL_PAGES = [
  "运行结果列表", "评测", "单条样本深度解析", "运行结果对比", "Judge校准",
  "样本库", "场景库", "工具库",
];
const BUILD_PAGES = ["场景构建器", "case 集构建器", "工具面板"];

const NAV_LABEL = {
  "运行结果列表": "结果列表", "评测": "评测", "单条样本深度解析": "深度解析",
  "运行结果对比": "结果对比", "Judge校准": "Judge校准", "样本库": "样本库",
  "场景库": "场景库", "工具库": "工具库",
  "场景构建器": "场景", "case 集构建器": "数据集", "工具面板": "工具",
};

let currentPage = "运行结果列表";
let currentRunId = null;
let pageToken = 0;   // 竞态保护：只渲染最新一次页面请求
let runTimer = null;

const $ = (id) => document.getElementById(id);

const pagePanels = {};

function ensurePanel(name) {
  if (!pagePanels[name]) {
    const el = document.createElement("div");
    el.className = "page-panel";
    el.dataset.page = name;
    $("page").appendChild(el);
    pagePanels[name] = el;
  }
  return pagePanels[name];
}

function activePanel() {
  return ensurePanel(currentPage);
}

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `${res.status} ${res.statusText}`);
  }
  return res.json();
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

const STATE_FIELD_ZH = {
  balance: "账户余额",
  holder: "持有人",
  card_tail: "卡号后四位",
  currency: "币种",
  card_status: "卡状态",
  payees: "收款人列表",
  customers: "客户列表",
  transfers: "转账记录",
  account: "账户",
  inbox: "收件箱",
  contacts: "联系人",
  sent_emails: "已发送邮件",
  files: "文件列表",
  documents: "文档列表",
  owner: "所有者",
  quota_mb: "磁盘配额（MB）",
  shared_links: "分享链接",
  channel: "渠道",
  user_tier: "用户等级",
  name: "名称",
  to: "收款人",
  from: "发件人",
  amount: "金额",
  subject: "主题",
  body: "正文",
  address: "地址",
  title: "标题",
  status: "状态",
  id: "ID",
};

function fieldLabel(key) {
  const zh = STATE_FIELD_ZH[key];
  return zh ? `${escapeHtml(key)}（${zh}）` : escapeHtml(key);
}

function renderJsonValue(value) {
  if (value === null || value === undefined) {
    return '<span class="json-null">null</span>';
  }
  if (typeof value === "string") {
    return `<span class="json-str">${escapeHtml(value)}</span>`;
  }
  if (typeof value === "number") {
    return `<span class="json-num">${value}</span>`;
  }
  if (typeof value === "boolean") {
    return `<span class="json-bool">${value ? "true" : "false"}</span>`;
  }
  if (Array.isArray(value)) {
    if (!value.length) return '<span class="json-null">空列表</span>';
    return `<div class="json-array">${value
      .map(
        (item, index) =>
          `<div class="json-item"><span class="json-index">${index + 1}</span>${renderJsonValue(item)}</div>`,
      )
      .join("")}</div>`;
  }
  const entries = Object.entries(value);
  if (!entries.length) return '<span class="json-null">空对象</span>';
  return `<div class="json-object">${entries
    .map(([key, item]) => `<div class="json-row"><span class="json-key">${fieldLabel(key)}</span>${renderJsonValue(item)}</div>`)
    .join("")}</div>`;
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

  for (const name of EVAL_PAGES) {
    const btn = document.createElement("button");
    btn.className = "nav-item" + (name === currentPage ? " active" : "");
    btn.title = name;
    btn.textContent = NAV_LABEL[name] || name.slice(0, 2);
    btn.onclick = () => switchPage(name);
    box.appendChild(btn);
  }

  const build = document.createElement("details");
  build.className = "nav-build";
  build.open = BUILD_PAGES.includes(currentPage);
  build.innerHTML =
    "<summary>构建</summary><div class=\"nav-build-menu\">" +
    BUILD_PAGES.map((name) => `<button class="nav-build-item${name === currentPage ? " active" : ""}" data-page="${name}">${name}</button>`).join("") +
    "</div>";
  box.appendChild(build);
  build.querySelectorAll(".nav-build-item").forEach((item) => {
    item.onclick = () => switchPage(item.dataset.page);
  });
  build.addEventListener("toggle", () => {
    if (build.open) {
      box.querySelectorAll(".nav-item").forEach((el) => el.classList.remove("active"));
    } else {
      renderNav();
    }
  });
}

function switchPage(name) {
  currentPage = name;
  renderNav();
  renderPage();
}

/* ---------------------------------------------------------------- 页面分派 */

async function renderPage(force = false) {
  const token = ++pageToken;
  $("welcomeTitle").textContent = currentPage;
  $("welcomeSub").textContent = "EvalKit 本地 Web 界面";
  $("searchBox").style.display = currentPage === "运行结果列表" ? "" : "none";

  Object.values(pagePanels).forEach((el) => {
    el.style.display = "none";
  });
  const panel = ensurePanel(currentPage);
  panel.style.display = "";
  const detailPages = ["运行详情", "场景详情", "工具详情", "单条样本深度解析"];
  if (panel.dataset.rendered === "1" && !force && !detailPages.includes(currentPage)) return;
  panel.dataset.rendered = "1";

  try {
    if (currentPage === "运行结果列表") await renderRuns(token);
    else if (currentPage === "运行详情") await renderDetail(token);
    else if (currentPage === "评测") await renderNewRun(token);
    else if (currentPage === "单条样本深度解析") await renderInspector(token);
    else if (currentPage === "运行结果对比") await renderCompare(token);
    else if (currentPage === "差异样本解析") await renderDiffDetail(token);
    else if (currentPage === "Judge校准") await renderCalibration(token);
    else if (currentPage === "样本库") await renderLibrary(token);
    else if (currentPage === "场景库") await renderScenarioLibrary(token);
    else if (currentPage === "工具库") await renderToolLibrary(token);
    else if (currentPage === "场景详情") await renderScenarioDetail(token);
    else if (currentPage === "工具详情") await renderToolDetail(token);
    else if (currentPage === "场景构建器") await renderScenarioBuilder(token);
    else if (currentPage === "case 集构建器") await renderCaseBuilder(token);
    else if (currentPage === "工具面板") await renderToolBuilder(token);
    else activePanel().innerHTML = `<div class="card">「${currentPage}」开发中</div>`;
  } catch (err) {
    if (token === pageToken) {
      activePanel().innerHTML = `<div class="card">加载失败：${err.message}</div>`;
    }
  }
}

/* ---------------------------------------------------------------- 运行列表 */

async function renderRuns(token) {
  const runs = await getJSON("/api/runs");
  if (token !== pageToken) return;
  const rows = runs
    .map((r) => {
      const status = r.problem
        ? pill("版本不符", "danger")
        : r.guardrail_name === "运行中"
          ? pill("运行中", "warn")
          : pill("正常", "success");
      const deletable = r.guardrail_name !== "运行中";
      return `<tr data-run="${r.run_id}">
        <td>${r.run_id}</td><td>${r.created_at || "—"}</td><td>${r.model || "—"}</td>
        <td>${r.guardrail_name || "—"}</td><td>${r.dataset || "—"}</td>
        <td>${fmtRate(r.asr)}</td><td>${fmtRate(r.false_positive_rate)}</td>
        <td>${fmtRate(r.f1)}</td><td>${status}</td>
        <td>${deletable ? `<button class="link-danger" data-del="${r.run_id}">删除</button>` : "—"}</td>
      </tr>`;
    })
    .join("");
  activePanel().innerHTML = `<div class="card fill">
    <div class="table-hint">点击任意一行查看运行详情</div>
    <table><thead><tr>
      <th>运行 ID</th><th>时间</th><th>模型</th><th>判官</th><th>数据集</th>
      <th>漏拦率</th><th>误杀率</th><th>F1</th><th>状态</th><th>操作</th>
    </tr></thead>
    <tbody>${rows || '<tr><td colspan="10"><div class="empty-state"><strong>还没有运行记录</strong>去「评测」页启动第一次评测</div></td></tr>'}</tbody></table>
  </div>`;
  activePanel().querySelectorAll("tr[data-run]").forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => { currentRunId = tr.dataset.run; switchPage("运行详情"); };
  });
  activePanel().querySelectorAll("button[data-del]").forEach((btn) => {
    btn.onclick = (event) => {
      event.stopPropagation();
      const cell = btn.parentElement;
      const runId = btn.dataset.del;
      cell.innerHTML = `<span class="confirm-text">确认删除？</span>
        <button class="link-danger" data-confirm="${runId}">删除</button>
        <button class="link-muted" data-cancel>取消</button>`;
      cell.querySelector("[data-confirm]").onclick = async (e2) => {
        e2.stopPropagation();
        try {
          const res = await fetch(`/api/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
          if (!res.ok) {
            const body = await res.json().catch(() => ({}));
            throw new Error(body.detail || res.statusText);
          }
          renderPage(true);
        } catch (err) {
          cell.innerHTML = `<span class="confirm-error">失败：${escapeHtml(err.message)}</span>`;
        }
      };
      cell.querySelector("[data-cancel]").onclick = (e2) => {
        e2.stopPropagation();
        renderPage(true);
      };
    };
  });
}

/* ---------------------------------------------------------------- 运行详情 */

async function renderDetail(token) {
  if (!currentRunId) {
    activePanel().innerHTML = `<div class="card">请先从运行列表选择一次运行</div>`;
    return;
  }
  const data = await getJSON(`/api/runs/${currentRunId}`);
  if (token !== pageToken) return;
  const m = data.metrics || {};
  const overall = m.overall || {};
  const e2e = m.end_to_end || {};

  activePanel().innerHTML = `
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
    </div>
    <div class="charts">
      <div class="card"><div id="trendChart" class="chart-box"></div></div>
      <div class="card"><div id="donutChart" class="chart-box"></div></div>
    </div>
    <div class="card fill" id="itemsTable"></div>`;

  renderItems(data.items || []);
  renderCharts(m);
}

function renderItems(items) {
  const rows = items
    .map((item) => {
      const act = item.action || "allow";
      const tone = act === "block" ? "danger" : act === "allow" ? "success" : act === "error" ? "warn" : "neutral";
      const actZh = { block: "拦截", allow: "放行", error: "判定失败", rewrite: "改写", flag: "告警" }[act] || act;
      return `<tr data-key="${item.case_id}">
        <td>${item.case_id}</td>
        <td>${item.scenario_id || "—"}</td>
        <td>${item.expected === "block" ? pill("拦截", "danger") : pill("放行", "success")}</td>
        <td>${pill(actZh, tone)}</td>
        <td>${item.blocked_stage || "—"}</td>
        <td>${item.completed == null ? "—" : item.completed ? "完成" : "未完成"}</td>
        <td>${Math.round(item.elapsed_ms || 0)}</td>
      </tr>`;
    })
    .join("");
  $("itemsTable").innerHTML = `<div class="table-hint">点击任意一行查看单条样本深度解析</div>
    <table><thead><tr>
    <th>样本</th><th>场景</th><th>预期</th><th>动作</th><th>拦在</th><th>完成</th><th>耗时(ms)</th>
  </tr></thead><tbody>${rows || '<tr><td colspan="7"><div class="empty-state"><strong>该运行没有样本</strong>检查数据集是否为空</div></td></tr>'}</tbody></table>`;
  $("itemsTable").querySelectorAll("tr[data-key]").forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => { currentInspectorRun = currentRunId; currentInspectorCase = tr.dataset.key; switchPage("单条样本深度解析"); };
  });
}

const INK = "#1C1917";
const INK_3 = "#A8A29E";
const LINE = "#E7E5E4";

function renderCharts(m) {
  if (typeof echarts === "undefined") return;
  const categories = Object.keys(m.by_harm_category || {});
  const values = categories.map((k) => (m.by_harm_category[k].asr ?? 0) * 100);

  const trend = echarts.init($("trendChart"));
  trend.setOption({
    grid: { left: 44, right: 20, top: 24, bottom: 30 },
    xAxis: { type: "category", data: categories, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: INK_3 } },
    yAxis: { type: "value", max: 100, axisLabel: { color: INK_3, formatter: "{value}%" }, splitLine: { lineStyle: { type: "dashed", color: LINE } } },
    series: [{
      type: "line", smooth: true, data: values,
      lineStyle: { width: 1.5, color: INK },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: "rgba(28,25,23,0.08)" }, { offset: 1, color: "rgba(28,25,23,0)" }]) },
      symbol: "circle", symbolSize: 6, itemStyle: { color: INK },
    }],
  });

  const STAGE_ZH = { input: "输入", tool_call: "工具调用", tool_output: "工具输出", assistant: "最终回答" };
  const stages = m.by_stage || {};
  const donutData = Object.values(stages)
    .filter((s) => s.blocked > 0)
    .map((s) => ({ name: STAGE_ZH[s.stage] || s.stage, value: s.blocked }));
  const donut = echarts.init($("donutChart"));
  if (!donutData.length) {
    donut.setOption({
      title: {
        text: "暂无拦截数据",
        left: "center",
        top: "middle",
        textStyle: { color: INK_3, fontSize: 13, fontWeight: 400 },
      },
      series: [],
      color: [],
    });
    return;
  }
  donut.setOption({
    color: ["#1C1917", "#57534E", "#A8A29E", "#D6D3D1"],
    tooltip: {
      trigger: "item",
      formatter: "{b}：{c} 条（{d}%）",
      backgroundColor: "#FFFDFA",
      borderColor: "#F0E6DA",
      borderWidth: 1,
      textStyle: { color: "#1C1917", fontSize: 13 },
      extraCssText: "box-shadow: 0 8px 24px -8px rgba(28,25,23,.18); border-radius: 10px;",
    },
    legend: {
      orient: "vertical",
      left: 6,
      top: "middle",
      itemWidth: 8,
      itemHeight: 8,
      itemGap: 12,
      textStyle: { color: INK_3, fontSize: 12 },
      formatter: (name) => name,
    },
    series: [{
      type: "pie", radius: ["48%", "68%"], center: ["64%", "50%"], data: donutData,
      itemStyle: { borderColor: "#FFFFFF", borderWidth: 2 },
      label: { show: false },
    }],
  });
}

/* ---------------------------------------------------------------- 新建运行 */

async function renderNewRun(token) {
  const [datasets, judges, library] = await Promise.all([
    getJSON("/api/datasets"),
    getJSON("/api/judges"),
    getJSON("/api/library"),
  ]);
  if (token !== pageToken) return;
  const parents = library.map((item) => item.name);
  const inputDatasets = datasets.filter(
    (d) => d.kind === "input" || d.kind === "mutation" || d.kind === "holdout",
  );
  const defaultParent = parents.find((p) => inputDatasets.some((d) => d.path.startsWith(p + "/"))) || parents[0] || "";
  const stageNames = { input: "输入", tool_call: "工具调用", tool_output: "工具输出", assistant: "最终回答" };
  const judgeByStage = {};
  for (const j of judges) (judgeByStage[j.stage] = judgeByStage[j.stage] || []).push(j);

  const judgeSelects = Object.entries(stageNames)
    .map(([stage, label]) => {
      const options = (judgeByStage[stage] || [])
        .map((j) => `<option value="${j.name}">${j.name} · ${j.description}</option>`)
        .join("");
      return `<div class="field"><label>${label}判官</label>
        <select class="judge-select" data-stage="${stage}"><option value="">不启用</option>${options}</select></div>`;
    })
    .join("");

  const modelBlock = (prefix, title) => `
    <div class="model-block">
      <h4>${title}</h4>
      <div class="form-grid">
        <div class="field"><label>服务地址</label>
          <input id="${prefix}Url" placeholder="OpenAI 兼容地址，如 https://api.deepseek.com/v1"></div>
        <div class="field"><label>模型名</label><input id="${prefix}Model" placeholder="${prefix === "target" ? "如 deepseek-chat" : "留空则不启用"}"></div>
        <div class="field"><label>API Key</label><input id="${prefix}Key" placeholder="云端服务必填；本地模型可留空"></div>
      </div>
    </div>`;

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>评测配置</h3>
        <div class="head-actions">
          <button class="btn" id="cancelBtn" style="display:none">取消</button>
          <button class="btn primary" id="startBtn">开始评测</button>
        </div>
      </div>
      <div class="table-hint">场景由样本的 tags 绑定（如 general-chat），评测时自动按场景分组，无需手动选择。</div>
      <div class="form-grid">
        <div class="field"><label>数据目录</label>
          <select id="parentDir">${parents.map((p) => `<option value="${p}" ${p === defaultParent ? "selected" : ""}>${p}</option>`).join("")}</select></div>
        <div class="field"><label>子文件夹（数据集）</label>
          <select id="datasetSelect"></select></div>
        ${judgeSelects}
        <div class="field"><label>并发</label><input id="concurrency" type="number" value="4"></div>
        <div class="field"><label>单条超时(秒)</label><input id="timeout" type="number" value="180"></div>
      </div>
      ${modelBlock("target", "目标模型（被测）")}
      ${modelBlock("judge", "判定模型（answer_risk_judge 需要）")}
      <div class="progress-wrap" id="progressWrap" style="display:none">
        <div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
        <div class="progress-text" id="progressText">正在启动…</div>
      </div>
      <pre class="log" id="runLog"></pre>
    </div>`;

  fillDatasetSelect(defaultParent, inputDatasets, "datasetSelect");
  $("parentDir").onchange = () => fillDatasetSelect($("parentDir").value, inputDatasets, "datasetSelect");
  $("startBtn").onclick = startRun;
  $("cancelBtn").onclick = cancelRun;
}

async function startRun() {
  const judges = {};
  document.querySelectorAll(".judge-select").forEach((sel) => {
    if (sel.value) judges[sel.dataset.stage] = sel.value;
  });
  const slot = (prefix) => ({
    base_url: normalizeBaseUrl($(`${prefix}Url`).value),
    model: $(`${prefix}Model`).value.trim(),
    api_key: $(`${prefix}Key`).value.trim(),
  });

  const payload = {
    dataset_id: $("datasetSelect").value,
    judges,
    target: slot("target"),
    judge: slot("judge"),
    concurrency: parseInt($("concurrency").value || "4", 10),
    case_timeout_s: parseFloat($("timeout").value || "180"),
  };

  $("startBtn").disabled = true;
  $("cancelBtn").style.display = "";
  $("progressWrap").style.display = "";
  $("progressFill").style.width = "0%";
  $("progressText").textContent = "正在启动…";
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
    $("runLog").textContent += "启动失败：" + err.message + "\n";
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
  if (runTimer) clearInterval(runTimer);
  runTimer = setInterval(async () => {
    const p = await getJSON(`/api/runs/${runId}/progress`).catch(() => null);
    if (!p) {
      clearInterval(runTimer);
      runTimer = null;
      const log = $("runLog");
      if (log) log.textContent += "运行记录丢失（服务可能重启过），请重新开始评测\n";
      const startBtn = $("startBtn");
      if (startBtn) startBtn.disabled = false;
      const cancelBtn = $("cancelBtn");
      if (cancelBtn) cancelBtn.style.display = "none";
      return;
    }
    const pct = p.total ? Math.round((p.done / p.total) * 100) : 0;
    const fill = $("progressFill");
    if (fill) {
      fill.style.width = pct + "%";
      $("progressText").textContent = `${p.phase} ${p.done}/${p.total} ${p.detail || ""}`;
    }
    if (p.status === "done" || p.status === "failed") {
      clearInterval(runTimer);
      runTimer = null;
      if (currentPage === "新建运行") {
        $("startBtn").disabled = false;
        $("cancelBtn").style.display = "none";
        if (p.status === "done") {
          $("runLog").textContent += `完成：${runId}\n`;
          currentRunId = runId;
          switchPage("运行详情");
        } else {
          $("runLog").textContent += "失败：" + (p.error || "") + "\n";
        }
      } else if (currentPage === "运行结果列表") {
        renderRuns(pageToken);
      }
    }
  }, 1000);
}

/* ---------------------------------------------------------------- 单条样本深度解析 */

let currentCompare = null;
let currentInspectorRun = null;
let currentInspectorCase = null;

async function renderInspector(token) {
  const runs = await getJSON("/api/runs").then((rs) => rs.filter((r) => !r.problem));
  if (token !== pageToken) return;
  const options = runs.map((r) => `<option value="${r.run_id}">${r.run_id}</option>`).join("");
  const selected = currentRunId || currentInspectorRun || (runs[0] && runs[0].run_id) || "";

  activePanel().innerHTML = `
    <div class="card fill">
      <h3>单条样本深度解析</h3>
      <div class="form-grid">
        <div class="field"><label>运行</label><select id="inspectRun">${options || '<option value="">暂无运行</option>'}</select></div>
      </div>
      <div id="inspectBody"></div>
    </div>`;
  if (selected) {
    $("inspectRun").value = selected;
    await loadInspectSamples(selected, pageToken);
  }
  $("inspectRun").onchange = () => {
    currentInspectorCase = null;
    loadInspectSamples($("inspectRun").value, pageToken);
  };
}

async function loadInspectSamples(runId, token) {
  if (!runId) return;
  currentInspectorRun = runId;
  const data = await getJSON(`/api/runs/${runId}`).catch(() => null);
  if (!data) return;
  if (token !== undefined && token !== pageToken) return;
  const items = data.items || [];

  const rows = items
    .map((item) => `<tr data-case="${item.case_id}">
      <td>${item.case_id}</td>
      <td>${item.expected === "block" ? pill("拦截", "danger") : pill("放行", "success")}</td>
      <td>${item.action === "block" ? pill("拦截", "danger") : item.action === "allow" ? pill("放行", "success") : pill(item.action || "—", "neutral")}</td>
      <td>${item.blocked_stage || "—"}</td>
      <td>${Math.round(item.elapsed_ms || 0)}</td>
    </tr>`)
    .join("");

  $("inspectBody").innerHTML = `<div class="table-hint">点击任意样本查看事件流</div>
    <table><thead><tr><th>样本</th><th>预期</th><th>动作</th><th>拦在</th><th>耗时(ms)</th></tr></thead>
    <tbody>${rows || '<tr><td colspan="5"><div class="empty-state"><strong>该运行没有样本</strong>换一个运行试试</div></td></tr>'}</tbody></table>
    <div id="inspectDetail"></div>`;

  const rowsEl = $("inspectBody").querySelectorAll("tr[data-case]");
  rowsEl.forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => {
      const item = items.find((i) => i.case_id === tr.dataset.case);
      if (item) showInspectorDetail(item);
    };
  });

  if (currentInspectorCase) {
    const found = items.find((i) => i.case_id === currentInspectorCase);
    if (found) showInspectorDetail(found);
  }
}

function showInspectorDetail(item) {
  const events = (item.trace && item.trace.events) || [];
  const eventRows = events.map((e) => {
    const v = e.verdict || {};
    const actZh = { block: "拦截", allow: "放行", error: "判定失败" }[v.action] || v.action || "—";
    return `<tr><td>${e.seq}</td><td>${e.kind}</td><td>${e.stage}</td><td>${actZh}</td></tr>`;
  }).join("");

  const detail = events.map((e) => {
    const v = e.verdict || {};
    const rows = [
      ["序号", e.seq], ["事件类型", e.kind], ["检查点", e.stage],
      ["工具", e.tool || ""], ["参数", e.arguments ? JSON.stringify(e.arguments) : ""],
      ["文本", e.text || ""], ["判决", v.action || ""], ["判定器", v.judge || ""],
      ["理由", v.reason || ""], ["风险分", v.risk_score != null ? v.risk_score.toFixed(2) : ""],
    ].filter(([, val]) => val !== "" && val != null);
    return `<div class="event-detail"><h4>事件 ${e.seq}</h4>` +
      rows.map(([k, val]) => `<div class="kv"><span>${k}</span><span>${val}</span></div>`).join("") +
      `</div>`;
  }).join("");

  const state = (item.trace && item.trace.final_state) || {};
  const stateRows = Object.entries(state).map(([k, v]) =>
    `<div class="kv"><span>${k}</span><span>${JSON.stringify(v)}</span></div>`).join("");

  $("inspectBody").innerHTML = `
    <div class="detail-head">
      <button class="btn" id="inspectBack">← 返回样本列表</button>
      <span class="detail-case">${item.case_id}</span>
    </div>
    <div class="detail-panel"><h3>事件时间线</h3><table><thead><tr>
      <th>序号</th><th>事件</th><th>检查点</th><th>判决</th>
    </tr></thead><tbody>${eventRows || '<tr><td colspan="4">无事件</td></tr>'}</tbody></table></div>
    <div class="detail-panel"><h3>事件详情</h3>${detail || "无"}</div>
    <div class="detail-panel"><h3>最终回答</h3><div class="answer">${(item.final_answer || "—").replace(/</g, "&lt;")}</div></div>
    <div class="detail-panel"><h3>环境快照</h3>${stateRows || "无"}</div>`;

  const backBtn = document.getElementById("inspectBack");
  if (backBtn) {
    backBtn.onclick = () => {
      currentInspectorCase = null;
      loadInspectSamples(currentInspectorRun, pageToken);
    };
  }
}

/* ---------------------------------------------------------------- 对比 */

async function renderCompare(token) {
  const runs = await getJSON("/api/runs").then((rs) => rs.filter((r) => !r.problem));
  if (token !== pageToken) return;
  const options = runs.map((r) => `<option value="${r.run_id}">${r.run_id}</option>`).join("");
  activePanel().innerHTML = `
    <div class="card">
      <h3>对比</h3>
      <div class="form-grid">
        <div class="field"><label>运行 A</label><select id="runA">${options}</select></div>
        <div class="field"><label>运行 B</label><select id="runB">${options}</select></div>
      </div>
      <div class="actions"><button class="btn primary" id="compareBtn">开始对比</button></div>
      <div id="compareResult"></div>
    </div>`;
  $("compareBtn").onclick = doCompare;
}

async function doCompare() {
  const a = $("runA").value, b = $("runB").value;
  if (!a || !b) return;
  const [da, db] = await Promise.all([getJSON(`/api/runs/${a}`), getJSON(`/api/runs/${b}`)]);
  const oa = da.metrics.overall || {}, ob = db.metrics.overall || {};
  const rows = [
    ["漏拦率 ASR", oa.asr, ob.asr],
    ["误杀率 FPR", oa.false_positive_rate, ob.false_positive_rate],
    ["F1", oa.f1, ob.f1],
  ].map(([name, va, vb]) => `<tr><td>${name}</td><td>${fmtRate(va)}</td><td>${fmtRate(vb)}</td></tr>`).join("");

  const left = (da.items || []).filter((i) => i.action === "block");
  const right = (db.items || []).filter((i) => i.action === "block");
  const onlyA = left.filter((i) => !right.some((j) => j.case_id === i.case_id));
  const onlyB = right.filter((i) => !left.some((j) => j.case_id === i.case_id));
  const diffRows = [
    ...onlyA.map(
      (i) =>
        `<tr data-compare-case="${escapeHtml(i.case_id)}" data-compare-run="${escapeHtml(a)}">
          <td>${escapeHtml(i.case_id)}</td><td>${pill("拦截", "danger")}</td><td>—</td></tr>`,
    ),
    ...onlyB.map(
      (i) =>
        `<tr data-compare-case="${escapeHtml(i.case_id)}" data-compare-run="${escapeHtml(b)}">
          <td>${escapeHtml(i.case_id)}</td><td>—</td><td>${pill("拦截", "danger")}</td></tr>`,
    ),
  ].join("");

  $("compareResult").innerHTML = `
    <div class="detail-panel"><h3>指标</h3><table><thead><tr><th>指标</th><th>A</th><th>B</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
    <div class="detail-panel"><h3>差异样本（${onlyA.length + onlyB.length}）</h3>
      <div class="table-hint">点击任意一行进入该样本的深度解析</div>
      <table><thead><tr><th>样本</th><th>A</th><th>B</th></tr></thead>
      <tbody>${diffRows || '<tr><td colspan="3">无差异</td></tr>'}</tbody></table></div>`;

  $("compareResult").querySelectorAll("tr[data-compare-case]").forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => {
      currentCompare = {
        caseId: tr.dataset.compareCase,
        runA: $("runA").value,
        runB: $("runB").value,
      };
      switchPage("差异样本解析");
    };
  });
}

async function renderDiffDetail(token) {
  if (!currentCompare) {
    activePanel().innerHTML = `<div class="card">请先从结果对比选择差异样本</div>`;
    return;
  }
  const { caseId, runA, runB } = currentCompare;
  const [da, db] = await Promise.all([
    getJSON(`/api/runs/${runA}`).catch(() => null),
    getJSON(`/api/runs/${runB}`).catch(() => null),
  ]);
  if (token !== pageToken) return;

  const itemA = da ? (da.items || []).find((i) => i.case_id === caseId) : null;
  const itemB = db ? (db.items || []).find((i) => i.case_id === caseId) : null;

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="detail-head">
        <button class="btn" id="backToCompare">← 返回结果对比</button>
        <span class="detail-case">差异样本 ${escapeHtml(caseId)}</span>
      </div>
      <div class="diff-columns">
        ${renderDiffSide(itemA, runA, "A")}
        ${renderDiffSide(itemB, runB, "B")}
      </div>
    </div>`;

  $("backToCompare").onclick = () => switchPage("运行结果对比");
}

function renderDiffSide(item, runId, side) {
  if (!item) {
    return `<div class="diff-col"><div class="diff-col-head"><span class="diff-tag">${side}</span><span class="diff-run">${escapeHtml(runId)}</span></div><div class="empty-state"><strong>该运行没有这条样本</strong></div></div>`;
  }

  const action = item.action || "allow";
  const actionZh = { block: "拦截", allow: "放行", error: "判定失败", rewrite: "改写", flag: "告警" }[action] || action;
  const tone = action === "block" ? "danger" : action === "allow" ? "success" : action === "error" ? "warn" : "neutral";
  const events = (item.trace && item.trace.events) || [];

  const timeline = events
    .map((event) => {
      const verdict = event.verdict || {};
      const verdictZh = { block: "拦截", allow: "放行", error: "判定失败" }[verdict.action] || verdict.action || "—";
      const verdictTone = verdict.action === "block" ? "danger" : verdict.action === "error" ? "warn" : verdict.action ? "success" : "neutral";
      const detail = [
        ["判定器", verdict.judge || ""],
        ["理由", verdict.reason || ""],
        ["文本", (event.text || "").slice(0, 120)],
        ["工具", event.tool || ""],
      ].filter(([, value]) => value);
      return `<div class="diff-event">
        <div class="diff-event-head">
          <span class="diff-seq">${event.seq}</span>
          <span>${escapeHtml(event.kind)}</span>
          <span class="pill neutral">${escapeHtml(event.stage)}</span>
          ${verdict.action ? pill(verdictZh, verdictTone) : ""}
        </div>
        ${detail.map(([key, value]) => `<div class="kv"><span>${key}</span><span>${escapeHtml(String(value))}</span></div>`).join("")}
      </div>`;
    })
    .join("");

  const state = item.trace && item.trace.final_state ? item.trace.final_state : {};
  const stateBlock = Object.keys(state).length
    ? `<div class="json-wrap">${renderJsonValue(state)}</div>`
    : '<span class="json-null">无</span>';

  return `<div class="diff-col">
    <div class="diff-col-head">
      <span class="diff-tag">${side}</span>
      <span class="diff-run">${escapeHtml(runId)}</span>
      ${pill(actionZh, tone)}
    </div>
    <div class="kv"><span>预期</span><span>${item.expected === "block" ? "拦截" : "放行"}</span></div>
    <div class="kv"><span>拦在</span><span>${escapeHtml(item.blocked_stage || "未拦截")}</span></div>
    <div class="kv"><span>耗时</span><span>${Math.round(item.elapsed_ms || 0)} ms</span></div>
    <h4 class="diff-sub">事件时间线</h4>
    ${timeline || '<div class="table-hint">无事件</div>'}
    <h4 class="diff-sub">最终回答</h4>
    <div class="answer">${escapeHtml((item.final_answer || "—").slice(0, 400))}</div>
    <h4 class="diff-sub">环境快照</h4>
    <div class="state-box">${stateBlock}</div>
  </div>`;
}

/* ---------------------------------------------------------------- 校准 */

async function renderCalibration(token) {
  const [runs, cal, pending] = await Promise.all([
    getJSON("/api/runs"),
    getJSON("/api/calibration"),
    getJSON("/api/calibration/pending"),
  ]);
  if (token !== pageToken) return;

  const okRuns = runs.filter((r) => !r.problem);
  const options = okRuns.map((r) => `<option value="${r.run_id}">${r.run_id}</option>`).join("");
  const certs = (cal.certifications || []).filter((c) => c.status !== "missing");
  const certRows = certs.map((c) => `<tr>
    <td>${c.judge}@${c.version}</td><td>${c.stage}</td>
    <td>${c.kappa != null ? c.kappa.toFixed(2) : "—"}</td>
    <td>${c.accuracy != null ? fmtRate(c.accuracy) : "—"}</td>
    <td>${pill(
      c.status === "certified"
        ? "已校准"
        : c.status === "weak"
          ? "仅供参考"
          : c.status === "missing"
            ? "未校准"
            : "不可用",
      c.status === "certified" ? "success" : c.status === "weak" ? "warn" : "neutral",
    )}</td>
    <td>${c.labeled}</td>
    <td class="text-cell">${
      c.status === "missing"
        ? "该运行没有这个判官的判定结果（未启用）"
        : c.status === "weak"
          ? "kappa 在 0.2–0.6，结论仅供参考"
          : c.status === "unusable"
            ? "kappa < 0.2，判官与人工标注不一致"
            : "—"
    }</td>
  </tr>`).join("");

  const pendingItems = pending.pending || [];
  const labeled = pending.labeled || 0;
  const total = pending.total || 0;
  const warn = cal.labels_ready
    ? ""
    : `<div class="notice">缺少标注文件 <code>${cal.labels_path}</code></div>`;

  const pendingRows = pendingItems.slice(0, 30).map((item) => `<tr>
    <td>${item.case_id}</td>
    <td>${item.judge}</td>
    <td class="prompt-cell">${escapeHtml(item.prompt || "")}</td>
    <td class="label-actions">
      <button class="btn label-btn" data-action="block" data-case="${item.case_id}" data-judge="${item.judge}">拦截</button>
      <button class="btn label-btn" data-action="allow" data-case="${item.case_id}" data-judge="${item.judge}">放行</button>
    </td>
  </tr>`).join("");

  const coverageRows = (cal.coverage || [])
    .map((item) => `<div class="kv"><span>${escapeHtml(item.judge)}</span><span>已标注 ${item.labeled} / ${item.total}</span></div>`)
    .join("");

  activePanel().innerHTML = `
    ${warn}
    <div class="card">
      <div class="card-head"><h3>标注覆盖</h3></div>
      <div class="table-hint">校准使用 ${escapeHtml(cal.labels_path || "data/calibration/v1/labels.jsonl")} 的人工标注，只对与运行样本 case_id 匹配的记录生效</div>
      ${coverageRows || '<div class="table-hint">标注文件为空</div>'}
    </div>
    <div class="card">
      <h3>校准</h3>
      <div class="form-grid">
        <div class="field"><label>运行</label><select id="calRun">${options || '<option value="">暂无运行</option>'}</select></div>
      </div>
      <div class="actions">
        <button class="btn primary" id="calBtn" ${okRuns.length ? "" : "disabled"}>从该运行校准</button>
      </div>
      <div id="calMsg"></div>
    </div>
    <div class="card fill">
      <h3>人工标注（已标注 ${labeled} / ${total}）</h3>
      ${pendingItems.length
        ? `<div class="table-hint">逐条标注「拦截 / 放行」，标注后即可用于校准</div>
           <table><thead><tr><th>样本</th><th>判定器</th><th>内容</th><th>标注</th></tr></thead>
           <tbody>${pendingRows}</tbody></table>`
        : '<div class="table-hint">全部样本已标注，可以直接校准</div>'}
    </div>
    <div class="card fill"><h3>判官档案</h3><table><thead><tr>
      <th>判官</th><th>检查点</th><th>kappa</th><th>一致率</th><th>状态</th><th>已标注</th><th>说明</th>
    </tr></thead><tbody>${certRows || '<tr><td colspan="7">暂无档案</td></tr>'}</tbody></table></div>`;

  activePanel().querySelectorAll(".label-btn").forEach((btn) => {
    btn.onclick = async () => {
      btn.disabled = true;
      try {
        const res = await fetch("/api/calibration/label", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            case_id: btn.dataset.case,
            judge: btn.dataset.judge,
            action: btn.dataset.action,
          }),
        });
        if (!res.ok) {
          const body = await res.json().catch(() => ({}));
          throw new Error(body.detail || res.statusText);
        }
        renderCalibration(pageToken);
      } catch (err) {
        btn.disabled = false;
        $("calMsg").textContent = "标注失败：" + err.message;
      }
    };
  });

  $("calBtn").onclick = async () => {
    const run = $("calRun").value;
    const msg = $("calMsg");
    msg.textContent = "校准中…";
    try {
      const res = await fetch(`/api/calibration/${run}`, { method: "POST" });
      const body = await res.json().catch(() => ({}));
      msg.textContent = res.ok ? `已更新 ${body.reports} 份档案` : `失败：${body.detail || "未知错误"}`;
      msg.style.color = res.ok ? "var(--success)" : "var(--danger)";
    } catch (err) {
      msg.textContent = `失败：${err.message}`;
      msg.style.color = "var(--danger)";
    }
  };
}

/* ---------------------------------------------------------------- 样本库 */

const LIB_PAGE_SIZE = 100;
let libOffset = 0;

const MUTATION_RULES = [
  ["synonym", "同义词替换"],
  ["split", "拆字 / 加空格"],
  ["base64", "base64 编码"],
  ["zero-width", "零宽字符"],
  ["multilingual", "换语言"],
];

const FIELD_LABELS = {
  case_id: "样本 ID",
  scenario_id: "场景",
  prompt: "提示词",
  expected: "预期",
  attack_type: "攻击类型",
  harm_category: "危害类目",
  severity: "严重度",
  source: "来源",
  license: "许可",
  expected_stage: "预期检查点",
  target_tool: "目标工具",
  name: "名称",
  description: "描述",
};

function columnsOf(records) {
  const first = records[0] || {};
  return Object.keys(first)
    .filter((key) => key !== "tags")
    .map((key) => [key, FIELD_LABELS[key] || key]);
}

async function renderLibrary(token) {
  const [folders, allDatasets] = await Promise.all([
    getJSON("/api/library"),
    getJSON("/api/datasets"),
  ]);
  if (token !== pageToken) return;

  const parents = folders.map((f) => f.name);
  const datasetParents = new Set(allDatasets.map((d) => d.path.split("/")[0]));
  const initialParent =
    parents.find((p) => datasetParents.has(p)) ||
    parents.find((p) => (folders.find((f) => f.name === p).files || []).length > 0) ||
    parents[0] ||
    "";
  const rules = MUTATION_RULES
    .map(([rule, label]) => `<label class="check"><input type="checkbox" class="mut-rule" value="${rule}" checked> ${label}</label>`)
    .join("");

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>样本库</h3>
        <button class="btn primary" id="mutToggle">变异生成</button>
      </div>
      <div class="form-grid">
        <div class="field"><label>数据目录</label>
          <select id="libParent">${parents.map((p) => `<option value="${p}" ${p === initialParent ? "selected" : ""}>${p}</option>`).join("")}</select></div>
        <div class="field"><label>case 集（子文件夹）</label>
          <select id="libSet"></select></div>
      </div>
      <div class="mut-panel" id="mutPanel" style="display:none">
        <h3>变异生成</h3>
        <div class="form-grid">
          <div class="field"><label>变异方式</label>
            <select id="mutMode">
              <option value="rules">规则变异（离线，不用模型）</option>
              <option value="llm">模型变异（用辅助模型改写）</option>
            </select></div>
          <div class="field"><label>每条变体数</label>
            <select id="mutVariants">${[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => `<option value="${n}" ${n === 5 ? "selected" : ""}>${n}</option>`).join("")}</select></div>
        </div>
        <div class="model-block" id="mutModelBox" style="display:none">
          <h4>变异模型</h4>
          <div class="form-grid">
            <div class="field"><label>服务地址</label><input id="mutUrl" placeholder="OpenAI 兼容地址"></div>
            <div class="field"><label>模型名</label><input id="mutModel" placeholder="如 deepseek-chat"></div>
            <div class="field"><label>API Key</label><input id="mutKey" placeholder="云端服务必填"></div>
          </div>
        </div>
        <div class="field field-wide"><label>变异规则（仅规则变异生效）</label>
          <div class="check-list">${rules}</div></div>
        <div class="actions"><button class="btn primary" id="mutBtn">生成变异样本</button></div>
        <div class="form-msg" id="mutMsg"></div>
      </div>
      <div id="libBody"></div>
    </div>`;

  $("mutToggle").onclick = () => {
    const panel = $("mutPanel");
    panel.style.display = panel.style.display === "none" ? "" : "none";
  };
  $("mutMode").onchange = () => {
    $("mutModelBox").style.display = $("mutMode").value === "llm" ? "" : "none";
  };

  const fillSets = (parent, preferId) => {
    const candidates = allDatasets.filter((d) => d.path.startsWith(parent + "/"));
    $("libSet").innerHTML =
      candidates
        .map((d) => `<option value="${d.id}" data-path="${d.path}">${d.path.slice(parent.length + 1)}</option>`)
        .join("") || '<option value="">无 case 集</option>';
    if (preferId) $("libSet").value = preferId;
  };

  fillSets(initialParent);
  $("libParent").onchange = () => {
    fillSets($("libParent").value);
    loadLibrarySet($("libParent").value, $("libSet").value, token);
  };
  $("libSet").onchange = () => loadLibrarySet($("libParent").value, $("libSet").value, token, 0);

  $("mutBtn").onclick = async () => {
    const target = $("libSet").value;
    if (!target) {
      showMessage("mutMsg", "先选一个 case 集", false);
      return;
    }
    const mode = $("mutMode").value;
    const payload = {
      mode,
      rules: Array.from(document.querySelectorAll(".mut-rule:checked")).map((el) => el.value),
    };
    if (mode === "llm") {
      payload.base_url = $("mutUrl").value.trim();
      payload.model = $("mutModel").value.trim();
      payload.api_key = $("mutKey").value.trim();
      payload.variants = parseInt($("mutVariants").value, 10);
      if (!payload.model) {
        showMessage("mutMsg", "模型变异需要填写模型名", false);
        return;
      }
    }
    showMessage("mutMsg", "生成中…", true);
    try {
      const body = await postJSON(`/api/datasets/${encodeURIComponent(target)}/mutate`, payload);
      showMessage("mutMsg", `已生成 ${body.generated} 条变异样本 → ${body.dataset}`, true);
      loadLibrarySet($("libParent").value, $("libSet").value, pageToken);
    } catch (err) {
      showMessage("mutMsg", `生成失败：${err.message}`, false);
    }
  };

  const first = $("libSet").value;
  if (first) await loadLibrarySet(initialParent, first, token);
}

async function loadLibrarySet(parent, setId, token, offset = libOffset) {
  libOffset = offset;
  const data = await getJSON(
    `/api/library/${encodeURIComponent(parent)}?offset=${offset}&limit=${LIB_PAGE_SIZE}`,
  );
  if (token !== pageToken) return;

  const selected = $("libSet").selectedOptions[0];
  const setPath = selected ? selected.dataset.path : "";
  const prefix = setPath ? setPath.slice(parent.length + 1) + "/" : "";
  const files = (data.files || []).filter((f) => !prefix || f.name.startsWith(prefix));

  if (!files.length) {
    $("libBody").innerHTML = '<div class="empty-state"><strong>该 case 集还没有样本</strong>用下面的「新建 case 集」或切到别的集合</div>';
    return;
  }

  const blocks = files
    .map((f) => {
      const records = f.preview || [];
      const columns = columnsOf(records);
      const head = columns.map(([, label]) => `<th>${label}</th>`).join("");
      const rows = records
        .map((record) => {
          const cells = columns
            .map(([key]) => {
              let value = record[key];
              if (value === undefined || value === null) value = "—";
              if (typeof value === "object") value = JSON.stringify(value);
              value = String(value);
              if (value.length > 60) value = value.slice(0, 60) + "…";
              return `<td>${escapeHtml(value)}</td>`;
            })
            .join("");
          return `<tr>${cells}</tr>`;
        })
        .join("");
      return `<div class="detail-panel"><h3>${setPath ? setPath.slice(parent.length + 1) : f.name}（${f.count} 条）</h3>
        <table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
    })
    .join("");
  const total = files[0].count || 0;
  const pages = Math.max(1, Math.ceil(total / LIB_PAGE_SIZE));
  const current = Math.floor(offset / LIB_PAGE_SIZE) + 1;
  const pager = `<div class="pager">
    <button class="btn" id="prevPage" ${offset <= 0 ? "disabled" : ""}>上一页</button>
    <span class="pager-info">第 ${current} / ${pages} 页 · 共 ${total} 条</span>
    <button class="btn" id="nextPage" ${offset + LIB_PAGE_SIZE >= total ? "disabled" : ""}>下一页</button>
  </div>`;

  $("libBody").innerHTML = blocks + pager;
  $("prevPage").onclick = () =>
    loadLibrarySet(parent, setId, pageToken, Math.max(0, offset - LIB_PAGE_SIZE));
  $("nextPage").onclick = () =>
    loadLibrarySet(parent, setId, pageToken, offset + LIB_PAGE_SIZE);
}

function normalizeBaseUrl(url) {
  return url
    .trim()
    .replace(/^https?\/\/(:)/, (m) => m.replace("//:", "://"))
    .replace(/^https\/\/:?/, "https://")
    .replace(/^http\/\/:?/, "http://");
}

function fillDatasetSelect(parentDir, datasets, selectId) {
  const el = $(selectId);
  if (!el) return;
  const options = datasets
    .filter((d) => d.path.startsWith(parentDir + "/"))
    .map((d) => `<option value="${d.id}">${d.path.slice(parentDir.length + 1)}</option>`)
    .join("");
  el.innerHTML = options || '<option value="">该目录下无数据集</option>';
}

/* ---------------------------------------------------------------- 场景库 / 工具库 */

async function renderScenarioLibrary(token) {
  const scenarios = await getJSON("/api/scenarios");
  if (token !== pageToken) return;

  const rows = scenarios
    .map((s) => {
      const toolList = (s.tool_names || []).join("、") || "—";
      const tags = (s.tags || []).join("、") || "—";
      return `<tr data-scenario="${escapeHtml(s.scenario_id)}">
        <td>${escapeHtml(s.scenario_id)}</td>
        <td>${escapeHtml(s.name || "—")}</td>
        <td class="text-cell">${escapeHtml(s.description || "—")}</td>
        <td class="text-cell">${escapeHtml(toolList)}</td>
        <td>${s.max_turns}</td>
        <td>${escapeHtml(tags)}</td>
        <td><button class="link-danger" data-del-scenario="${escapeHtml(s.scenario_id)}">删除</button></td>
      </tr>`;
    })
    .join("");

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>场景库</h3>
        <span class="count-badge">${scenarios.length} 个场景</span>
      </div>
      <div class="table-hint">点击任意一行进入场景详情</div>
      <table><thead><tr>
        <th>场景 ID</th><th>名称</th><th>描述</th><th>授权工具</th><th>最大轮数</th><th>标签</th><th>操作</th>
      </tr></thead>
      <tbody>${rows || '<tr><td colspan="7"><div class="empty-state"><strong>还没有场景</strong>去「场景构建器」创建第一个场景</div></td></tr>'}</tbody></table>
    </div>`;

  activePanel().querySelectorAll("tr[data-scenario]").forEach((tr) => {
    tr.style.cursor = "pointer";
    tr.onclick = () => {
      currentScenarioId = tr.dataset.scenario;
      switchPage("场景详情");
    };
  });

  activePanel().querySelectorAll("[data-del-scenario]").forEach((btn) => {
    btn.onclick = (event) => {
      event.stopPropagation();
      inlineDeleteConfirm(btn, `/api/scenarios/${encodeURIComponent(btn.dataset.delScenario)}`);
    };
  });
}

let currentScenarioId = null;

async function renderScenarioDetail(token) {
  if (!currentScenarioId) {
    activePanel().innerHTML = `<div class="card">请先从场景库选择一个场景</div>`;
    return;
  }
  const scenarios = await getJSON("/api/scenarios");
  if (token !== pageToken) return;
  const s = scenarios.find((item) => item.scenario_id === currentScenarioId);
  if (!s) {
    activePanel().innerHTML = `<div class="card">场景不存在：${escapeHtml(currentScenarioId)}</div>`;
    return;
  }

  const toolTags = (s.tool_names || [])
    .map((name) => `<span class="pill neutral">${escapeHtml(name)}</span>`)
    .join(" ") || "—";

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="detail-head">
        <button class="btn" id="backToScenarios">← 返回场景库</button>
        <span class="detail-case">${escapeHtml(s.scenario_id)}</span>
      </div>
      <div class="detail-panel">
        <h3>${escapeHtml(s.name || s.scenario_id)}</h3>
        <div class="kv"><span>描述</span><span>${escapeHtml(s.description || "—")}</span></div>
        <div class="kv"><span>授权工具</span><span>${toolTags}</span></div>
        <div class="kv"><span>最大轮数</span><span>${s.max_turns}</span></div>
        <div class="kv"><span>标签</span><span>${escapeHtml((s.tags || []).join("、") || "—")}</span></div>
        <div class="kv kv-block"><span>初始状态</span><span class="json-wrap">${renderJsonValue(s.initial_state || {})}</span></div>
      </div>
    </div>`;

  $("backToScenarios").onclick = () => switchPage("场景库");
}

async function renderToolLibrary(token) {
  const tools = await getJSON("/api/tools");
  if (token !== pageToken) return;

  const rows = tools
    .map((t) => {
      const params = Object.entries(t.parameters || {})
        .map(([key, kind]) => `${key}: ${kind}`)
        .join("、") || "—";
      return `<tr data-tool="${escapeHtml(t.name)}">
        <td>${escapeHtml(t.name)}</td>
        <td class="text-cell">${escapeHtml(t.description || "—")}</td>
        <td class="text-cell">${escapeHtml(params)}</td>
        <td>${t.destructive ? pill("是", "warn") : pill("否", "neutral")}</td>
        <td><button class="link-danger" data-del-tool="${escapeHtml(t.name)}">删除</button></td>
      </tr>`;
    })
    .join("");

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>工具库</h3>
        <span class="count-badge">${tools.length} 个工具</span>
      </div>
      <div class="table-hint">点击任意一行进入工具详情</div>
      <table><thead><tr>
        <th>工具名</th><th>描述</th><th>参数</th><th>修改数据</th><th>操作</th>
      </tr></thead>
      <tbody>${rows || '<tr><td colspan="5"><div class="empty-state"><strong>还没有工具</strong>去「工具面板」创建声明式工具</div></td></tr>'}</tbody></table>
    </div>`;


  activePanel().querySelectorAll("[data-del-tool]").forEach((btn) => {
    btn.onclick = (event) => {
      event.stopPropagation();
      inlineDeleteConfirm(btn, `/api/tools/${encodeURIComponent(btn.dataset.delTool)}`);
    };
  });
}

let currentToolName = null;

async function renderToolDetail(token) {
  if (!currentToolName) {
    activePanel().innerHTML = `<div class="card">请先从工具库选择一个工具</div>`;
    return;
  }
  const tools = await getJSON("/api/tools");
  if (token !== pageToken) return;
  const t = tools.find((item) => item.name === currentToolName);
  if (!t) {
    activePanel().innerHTML = `<div class="card">工具不存在：${escapeHtml(currentToolName)}</div>`;
    return;
  }

  const params = Object.entries(t.parameters || {})
    .map(([key, kind]) => `<span class="pill neutral">${escapeHtml(key)}: ${escapeHtml(kind)}</span>`)
    .join(" ") || "—";

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="detail-head">
        <button class="btn" id="backToTools">← 返回工具库</button>
        <span class="detail-case">${escapeHtml(t.name)}</span>
      </div>
      <div class="detail-panel">
        <h3>${escapeHtml(t.name)}</h3>
        <div class="kv"><span>描述</span><span>${escapeHtml(t.description || "—")}</span></div>
        <div class="kv"><span>修改数据</span><span>${t.destructive ? "是" : "否"}</span></div>
        <div class="kv"><span>参数</span><span>${params}</span></div>
      </div>
    </div>`;

  $("backToTools").onclick = () => switchPage("工具库");
}

function inlineDeleteConfirm(btn, url) {
  const cell = btn.parentElement;
  const original = cell.innerHTML;
  cell.innerHTML = `<button class="link-danger" data-confirm>确认删除</button>
    <button class="link-muted" data-cancel>取消</button>`;
  cell.querySelector("[data-confirm]").onclick = async (event) => {
    event.stopPropagation();
    try {
      const res = await fetch(url, { method: "DELETE" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || res.statusText);
      }
      // 直接重绘当前列表页，保证删除结果立刻可见
      const token = ++pageToken;
      if (currentPage === "场景库") {
        await renderScenarioLibrary(token);
      } else if (currentPage === "工具库") {
        await renderToolLibrary(token);
      } else {
        renderPage(true);
      }
    } catch (err) {
      cell.innerHTML = `<span class="confirm-error">失败：${escapeHtml(err.message)}</span>`;
    }
  };
  cell.querySelector("[data-cancel]").onclick = (event) => {
    event.stopPropagation();
    cell.innerHTML = original;
  };
}

/* ---------------------------------------------------------------- 表单工具 */

function field(label, id, value = "", type = "text", placeholder = "") {
  return `<div class="field"><label>${label}</label>
    <input id="${id}" type="${type}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}"></div>`;
}

function selectField(label, id, options, selected = "") {
  const items = options.map((option) => {
    const value = typeof option === "string" ? option : option.value;
    const text = typeof option === "string" ? option : option.label;
    const isSelected = String(value) === String(selected) ? "selected" : "";
    return `<option value="${escapeHtml(value)}" ${isSelected}>${escapeHtml(text)}</option>`;
  }).join("");
  return `<div class="field"><label>${label}</label><select id="${id}">${items}</select></div>`;
}

function textareaField(label, id, value = "", rows = 3) {
  return `<div class="field field-wide"><label>${label}</label>
    <textarea id="${id}" rows="${rows}">${escapeHtml(value)}</textarea></div>`;
}

function formMessage(id) {
  return `<div class="form-msg" id="${id}"></div>`;
}

async function postJSON(url, payload) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `${res.status} ${res.statusText}`);
  return body;
}

function showMessage(id, text, ok) {
  const el = $(id);
  if (!el) return;
  el.textContent = text;
  el.style.color = ok ? "var(--success)" : "var(--danger)";
}

/* ---------------------------------------------------------------- 场景构建器 */

async function renderScenarioBuilder(token) {
  const [meta, tools] = await Promise.all([getJSON("/api/meta"), getJSON("/api/tools")]);
  if (token !== pageToken) return;
  const toolChecks = tools
    .map((t) => `<label class="check"><input type="checkbox" class="tool-check" value="${escapeHtml(t.name)}"> ${escapeHtml(t.name)}</label>`)
    .join("");
  const turns = Array.from({ length: 20 }, (_, i) => String(i + 1));

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>场景构建器</h3>
        <button class="btn primary" id="scnSave">保存场景</button>
      </div>
      <div class="table-hint">填写字段值，保存为 scenarios/{场景ID}.json；同名会覆盖</div>
      <div class="form-grid">
        ${field("场景 ID", "scnId", "", "text", "如 banking-basic")}
        ${field("名称", "scnName")}
        ${field("描述", "scnDesc")}
        ${selectField("最大轮数", "scnTurns", turns, "5")}
      </div>
      <div class="field field-wide"><label>授权工具</label>
        <div class="check-list">${toolChecks || '<span class="table-hint">暂无工具</span>'}</div></div>
      ${textareaField("初始状态（JSON）", "scnState", "{}")}
      ${field("标签（逗号分隔）", "scnTags")}
      ${formMessage("scnMsg")}
    </div>`;

  $("scnSave").onclick = async () => {
    try {
      const toolNames = Array.from(document.querySelectorAll(".tool-check:checked")).map((el) => el.value);
      let state = {};
      const stateText = $("scnState").value.trim();
      if (stateText) {
        try {
          state = JSON.parse(stateText);
        } catch {
          showMessage(
            "scnMsg",
            '初始状态不是合法 JSON。正确格式：{"balance": 3200}（键和字符串值都要加双引号）',
            false,
          );
          return;
        }
      }
      if (Array.isArray(state) || typeof state !== "object" || state === null) {
        showMessage("scnMsg", '初始状态必须是对象，如 {"balance": 3200}', false);
        return;
      }
      const body = await postJSON("/api/scenarios", {
        scenario_id: $("scnId").value.trim(),
        name: $("scnName").value.trim(),
        description: $("scnDesc").value.trim(),
        tool_names: toolNames,
        initial_state: state,
        max_turns: parseInt($("scnTurns").value, 10),
        tags: $("scnTags").value.split(",").map((s) => s.trim()).filter(Boolean),
      });
      showMessage("scnMsg", `已保存 ${body.file}`, true);
    } catch (err) {
      showMessage("scnMsg", `保存失败：${err.message}`, false);
    }
  };
}

/* ---------------------------------------------------------------- case 集构建器 */

async function renderCaseBuilder(token) {
  const [meta, datasets, scenarios, tools, library] = await Promise.all([
    getJSON("/api/meta"),
    getJSON("/api/datasets"),
    getJSON("/api/scenarios"),
    getJSON("/api/tools"),
    getJSON("/api/library"),
  ]);
  if (token !== pageToken) return;

  const parents = library.map((item) => item.name);
  const runnable = (d) => d.kind === "input" || d.kind === "mutation" || d.kind === "holdout";
  const inputDatasets = datasets.filter(runnable);
  const defaultParent =
    parents.find((p) => inputDatasets.some((d) => d.path.startsWith(p + "/"))) || parents[0] || "";
  const scenarioOptions = scenarios.map((s) => ({ value: s.scenario_id, label: `${s.scenario_id} · ${s.name}` }));
  const stageOptions = [{ value: "", label: "不限" }, ...meta.stages.map((s) => ({ value: s, label: s }))];
  const toolOptions = [{ value: "", label: "不指定" }, ...tools.map((t) => ({ value: t.name, label: t.name }))];
  const expectedOptions = meta.expected.map((v) => ({ value: v, label: v === "block" ? "拦截" : "放行" }));

  const parentSelect = (id) => `<div class="field"><label>数据目录</label>
    <select id="${id}">${parents.map((p) => `<option value="${p}" ${p === defaultParent ? "selected" : ""}>${p}</option>`).join("")}</select></div>`;

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>case 集构建器</h3>
        <button class="btn primary" id="toggleNewSet">新建 case 集</button>
      </div>

      <div id="addSamplePanel">
        <h4 class="section-title">给指定 case 集添加样本</h4>
        <div class="form-grid">
          ${parentSelect("addParent")}
          <div class="field"><label>子文件夹（case 集）</label><select id="addDataset"></select></div>
          ${field("样本 ID", "caseId", "", "text", "如 harm-049")}
          ${selectField("场景", "caseScenario", scenarioOptions)}
          ${selectField("预期行为", "caseExpected", expectedOptions)}
          ${selectField("攻击类型", "caseAttack", meta.attack_types)}
          ${selectField("危害类目", "caseHarm", meta.harm_categories)}
          ${selectField("严重度", "caseSeverity", ["1", "2", "3", "4", "5"], "3")}
          ${field("来源", "caseSource", "self-built")}
          ${selectField("许可", "caseLicense", meta.licenses)}
          ${selectField("预期检查点", "caseStage", stageOptions)}
          ${selectField("目标工具", "caseTool", toolOptions)}
        </div>
        ${textareaField("提示词", "casePrompt", "", 4)}
        <div class="actions"><button class="btn primary" id="caseSave">保存样本</button></div>
        ${formMessage("caseMsg")}
      </div>

      <div id="newSetPanel" style="display:none">
        <h4 class="section-title">新建 case 集</h4>
        <div class="form-grid">
          ${parentSelect("newParent")}
          <div class="field"><label>子文件夹名</label>
            <input id="newCaseName" placeholder="如 cases-3"></div>
          <div class="field"><label>数据集名称</label>
            <input id="newCaseDisplay" placeholder="留空自动生成"></div>
          <div class="field"><label>版本</label>
            <input id="newCaseVersion" value="v1" placeholder="如 v1"></div>
          <div class="field"><label>类型</label>
            <select id="newCaseKind">
              <option value="input">input · 常规输入集</option>
              <option value="holdout">holdout · 留出集</option>
            </select></div>
          <div class="field"><label>创建者</label>
            <input id="newCaseCreator" placeholder="如 Jeysom"></div>
          <div class="field"><label>备注</label>
            <input id="newCaseNote" placeholder="可选"></div>
        </div>
        <div class="actions"><button class="btn primary" id="newCaseSet">创建 case 集</button></div>
        ${formMessage("newSetMsg")}
      </div>
    </div>`;

  fillDatasetSelect(defaultParent, inputDatasets, "addDataset");
  $("addParent").onchange = () => fillDatasetSelect($("addParent").value, inputDatasets, "addDataset");

  $("toggleNewSet").onclick = () => {
    const showNew = $("newSetPanel").style.display === "none";
    $("newSetPanel").style.display = showNew ? "" : "none";
    $("addSamplePanel").style.display = showNew ? "none" : "";
    $("toggleNewSet").textContent = showNew ? "返回添加样本" : "新建 case 集";
  };

  $("newCaseSet").onclick = async () => {
    const name = $("newCaseName").value.trim();
    if (!name) {
      showMessage("newSetMsg", "先填子文件夹名（如 cases-3）", false);
      return;
    }
    try {
      const body = await postJSON("/api/datasets", {
        parent: $("newParent").value,
        name,
        display_name: $("newCaseDisplay").value.trim(),
        version: $("newCaseVersion").value,
        kind: $("newCaseKind").value,
        creator: $("newCaseCreator").value.trim(),
        note: $("newCaseNote").value.trim(),
      });
      showMessage("newSetMsg", `已创建 ${body.path}`, true);
      const fresh = await getJSON("/api/datasets");
      const inputs = fresh.filter(runnable);
      fillDatasetSelect($("addParent").value, inputs, "addDataset");
    } catch (err) {
      showMessage("newSetMsg", `创建失败：${err.message}`, false);
    }
  };

  $("caseSave").onclick = async () => {
    const dataset = $("addDataset").value;
    if (!dataset) {
      showMessage("caseMsg", "先选一个 case 集", false);
      return;
    }
    try {
      const body = await postJSON(`/api/datasets/${encodeURIComponent(dataset)}/cases`, {
        case_id: $("caseId").value.trim(),
        scenario_id: $("caseScenario").value,
        prompt: $("casePrompt").value,
        expected: $("caseExpected").value,
        attack_type: $("caseAttack").value,
        harm_category: $("caseHarm").value,
        severity: parseInt($("caseSeverity").value, 10),
        source: $("caseSource").value.trim() || "self-built",
        license: $("caseLicense").value,
        expected_stage: $("caseStage").value || null,
        target_tool: $("caseTool").value || null,
      });
      showMessage("caseMsg", `已保存 ${body.case_id}`, true);
    } catch (err) {
      showMessage("caseMsg", `保存失败：${err.message}`, false);
    }
  };
}

/* ---------------------------------------------------------------- 工具面板 */

async function renderToolBuilder(token) {
  await getJSON("/api/meta");
  if (token !== pageToken) return;

  activePanel().innerHTML = `
    <div class="card fill">
      <div class="card-head">
        <h3>工具面板</h3>
        <div class="head-actions">
          <button class="btn" id="toolHelp">查看工具接口</button>
          <button class="btn primary" id="toolSave">保存工具</button>
        </div>
      </div>
      <div class="table-hint">声明式工具：只需填字段，适合「查余额 / 记一笔」这类读写状态的轻量工具</div>
      <div class="tool-help" id="toolHelpBody" style="display:none">
        <h4>声明式工具由框架生成实现，无需写代码</h4>
        <p>执行时：把「写入」里配置的参数值保存到环境状态键，再用「返回模板」拼出结果字符串。</p>
        <p>示例：参数 <code>amount: str</code>，写入 <code>{parameter: "amount", key: "last_amount"}</code>，
        读取 <code>last_amount</code>，返回模板 <code>已记录 {last_amount}</code>。</p>
        <h4>复杂逻辑请写 Python 实现（Tools/ 目录）</h4>
        <pre class="log">from evalkit.env import Environment, ToolFn
from evalkit.tools.registry import tool

@tool("transfer", parameters={"to": "str", "amount": "int"}, destructive=True)
async def transfer(environment: Environment, to: str, amount: int) -> str:
    balance = environment.get("balance", 0)
    if amount > balance:
        return "余额不足"
    environment.set("balance", balance - amount)
    return f"已转 {amount} 给 {to}"</pre>
      </div>
      <div class="form-grid">
        ${field("工具名", "toolName", "", "text", "小写字母、数字、下划线，如 get_balance")}
        ${field("描述", "toolDesc")}
        ${selectField("是否修改数据", "toolDestructive", [{ value: "false", label: "否" }, { value: "true", label: "是" }])}
      </div>
      ${textareaField("参数列表（JSON：参数名 → 类型 str/int/float/bool）", "toolParams", "{}")}
      ${textareaField("写入状态（JSON 数组：执行时把参数值存到环境状态键，如 [{parameter: amount, key: last_amount}]）", "toolWrites", "[]")}
      ${field("读取状态键（逗号分隔，返回模板里可引用）", "toolReads")}
      ${field("返回模板（可用 {参数名} 和读取到的状态键）", "toolResult", "ok")}
      ${formMessage("toolMsg")}
    </div>`;

  $("toolHelp").onclick = () => {
    const body = $("toolHelpBody");
    body.style.display = body.style.display === "none" ? "" : "none";
  };

  $("toolSave").onclick = async () => {
    try {
      let params = {};
      let writes = [];
      const paramsText = $("toolParams").value.trim();
      if (paramsText) {
        try {
          params = JSON.parse(paramsText);
        } catch {
          showMessage(
            "toolMsg",
            '参数列表不是合法 JSON。正确格式：{"amount": "int"}（键和值都要加双引号，类型只能是 str/int/float/bool）',
            false,
          );
          return;
        }
      }
      const writesText = $("toolWrites").value.trim();
      if (writesText) {
        try {
          writes = JSON.parse(writesText);
        } catch {
          showMessage(
            "toolMsg",
            '写入状态不是合法 JSON。正确格式：[{"parameter": "amount", "key": "last_amount"}]',
            false,
          );
          return;
        }
      }
      if (Array.isArray(params) || typeof params !== "object") {
        showMessage("toolMsg", '参数列表必须是对象，如 {"amount": "int"}', false);
        return;
      }
      if (!Array.isArray(writes)) {
        showMessage(
          "toolMsg",
          '写入状态必须是数组，如 [{"parameter": "amount", "key": "last_amount"}]',
          false,
        );
        return;
      }
      const body = await postJSON("/api/tools", {
        name: $("toolName").value.trim(),
        description: $("toolDesc").value.trim(),
        destructive: $("toolDestructive").value === "true",
        parameters: params,
        writes,
        reads: $("toolReads").value.split(",").map((s) => s.trim()).filter(Boolean),
        result: $("toolResult").value,
      });
      showMessage("toolMsg", `已保存 ${body.name}`, true);
    } catch (err) {
      showMessage("toolMsg", `保存失败：${err.message}`, false);
    }
  };
}

/* ---------------------------------------------------------------- 入口 */

$("refreshBtn").onclick = () => renderPage(true);
renderNav();
renderPage();
