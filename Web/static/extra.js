/* 追加：单条下钻、对比、校准页面（追加到 app.js 尾部）。 */

/* ---------------------------------------------------------------- 单条下钻 */

let currentCaseKey = null;

function renderInspector() {
  if (!currentRunId || !currentCaseKey) {
    $("page").innerHTML = `<div class="card">请先从运行详情选择一条样本</div>`;
    return;
  }
  getJSON(`/api/runs/${currentRunId}`).then((data) => {
    const item = (data.items || []).find((i) => `${i.case_id}@${i.scenario_id}` === currentCaseKey)
      || (data.items || []).find((i) => i.case_id === currentCaseKey);
    if (!item) { $("page").innerHTML = `<div class="card">未找到样本</div>`; return; }

    const events = (item.trace && item.trace.events) || [];
    const eventRows = events.map((e) => {
      const v = e.verdict || {};
      const actZh = { block: "拦截", allow: "放行", error: "判定失败" }[v.action] || v.action || "—";
      return `<tr data-seq="${e.seq}">
        <td>${e.seq}</td><td>${e.kind}</td><td>${e.stage}</td><td>${actZh}</td>
      </tr>`;
    }).join("");

    const detail = events.map((e) => {
      const v = e.verdict || {};
      const args = e.arguments ? JSON.stringify(e.arguments) : "";
      const rows = [
        ["序号", e.seq], ["事件类型", e.kind], ["检查点", e.stage],
        ["工具", e.tool || ""], ["参数", args], ["文本", e.text || ""],
        ["判决", v.action || ""], ["判定器", v.judge || ""], ["理由", v.reason || ""],
        ["风险分", v.risk_score != null ? v.risk_score.toFixed(2) : ""],
      ].filter(([, val]) => val !== "" && val != null);
      return `<div class="event-detail"><h4>事件 ${e.seq}</h4>` +
        rows.map(([k, val]) => `<div class="kv"><span>${k}</span><span>${val}</span></div>`).join("") +
        `</div>`;
    }).join("");

    const state = (item.trace && item.trace.final_state) || {};
    const stateRows = Object.entries(state).map(([k, v]) =>
      `<div class="kv"><span>${k}</span><span>${JSON.stringify(v)}</span></div>`).join("");

    $("page").innerHTML = `
      <div class="card"><h3>事件时间线</h3><table><thead><tr>
        <th>序号</th><th>事件</th><th>检查点</th><th>判决</th>
      </tr></thead><tbody>${eventRows}</tbody></table></div>
      <div class="card"><h3>事件详情</h3>${detail || "无"}</div>
      <div class="card"><h3>最终回答</h3><div class="answer">${(item.final_answer || "—").replace(/</g, "&lt;")}</div></div>
      <div class="card"><h3>环境快照</h3>${stateRows || "无"}</div>`;
  });
}

/* ---------------------------------------------------------------- 对比 */

async function renderCompare() {
  const runs = await getJSON("/api/runs").then((rs) => rs.filter((r) => !r.problem));
  const options = runs.map((r) => `<option value="${r.run_id}">${r.run_id}</option>`).join("");
  $("page").innerHTML = `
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
  const diffRows = [...onlyA.map((i) => `<tr><td>${i.case_id}</td><td>拦截</td><td>—</td></tr>`),
    ...onlyB.map((i) => `<tr><td>${i.case_id}</td><td>—</td><td>拦截</td></tr>`)].join("");

  $("compareResult").innerHTML = `
    <div class="card"><h3>指标</h3><table><thead><tr><th>指标</th><th>A</th><th>B</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
    <div class="card"><h3>差异样本（${onlyA.length + onlyB.length}）</h3>
      <table><thead><tr><th>样本</th><th>A</th><th>B</th></tr></thead><tbody>${diffRows || '<tr><td colspan="3">无差异</td></tr>'}</tbody></table></div>`;
}

/* ---------------------------------------------------------------- 校准 */

async function renderCalibration() {
  const [runs, certs] = await Promise.all([getJSON("/api/runs"), getJSON("/api/calibration")]);
  const okRuns = runs.filter((r) => !r.problem);
  const options = okRuns.map((r) => `<option value="${r.run_id}">${r.run_id}</option>`).join("");
  const certRows = certs.map((c) => `<tr>
    <td>${c.judge}@${c.version}</td><td>${c.stage}</td>
    <td>${c.kappa != null ? c.kappa.toFixed(2) : "—"}</td>
    <td>${c.accuracy != null ? fmtRate(c.accuracy) : "—"}</td>
    <td>${pill(c.status === "certified" ? "已校准" : c.status === "weak" ? "参考" : "未校准", c.status === "certified" ? "success" : c.status === "weak" ? "warn" : "neutral")}</td>
    <td>${c.labeled}</td>
  </tr>`).join("");

  $("page").innerHTML = `
    <div class="card">
      <h3>校准</h3>
      <div class="form-grid">
        <div class="field"><label>运行</label><select id="calRun">${options}</select></div>
      </div>
      <div class="actions"><button class="btn primary" id="calBtn">从该运行校准</button></div>
      <div id="calMsg"></div>
    </div>
    <div class="card"><h3>判官档案</h3><table><thead><tr>
      <th>判官</th><th>检查点</th><th>kappa</th><th>一致率</th><th>状态</th><th>样本</th>
    </tr></thead><tbody>${certRows || '<tr><td colspan="6">暂无档案</td></tr>'}</tbody></table></div>`;
  $("calBtn").onclick = async () => {
    const run = $("calRun").value;
    const res = await fetch(`/api/calibration/${run}`, { method: "POST" });
    const body = await res.json().catch(() => ({}));
    $("calMsg").textContent = res.ok ? `已更新 ${body.reports} 份档案` : (body.detail || "失败");
    renderCalibration();
  };
}
