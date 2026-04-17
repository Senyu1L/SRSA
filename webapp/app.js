const state = {
  sessionId: `web-${Date.now()}`,
  activeDbId: null,
  availableDatabases: [],
  presets: [],
  lastPayload: null
};

const conversationEl = document.getElementById("conversation");
const queryFormEl = document.getElementById("query-form");
const queryInputEl = document.getElementById("query-input");
const submitButtonEl = document.getElementById("submit-button");
const dbSelectEl = document.getElementById("db-select");
const presetListEl = document.getElementById("preset-list");
const followUpListEl = document.getElementById("follow-up-list");
const sessionHistoryEl = document.getElementById("session-history");
const historyCountEl = document.getElementById("history-count");
const summaryCardsEl = document.getElementById("summary-cards");
const intentPanelEl = document.getElementById("intent-panel");
const planPanelEl = document.getElementById("plan-panel");
const resultTabEl = document.getElementById("results-tab");
const sqlTabEl = document.getElementById("sql-tab");
const llmBadgeEl = document.getElementById("llm-badge");
const runtimeModeValueEl = document.getElementById("runtime-mode-value");
const runtimeChannelValueEl = document.getElementById("runtime-channel-value");
const runtimeModelValueEl = document.getElementById("runtime-model-value");
const tabButtons = Array.from(document.querySelectorAll(".tab-button"));

const stageLabels = {
  received: "已接收",
  intent_parsed: "已解析意图",
  clarification_required: "需要澄清",
  clarified: "已澄清",
  schema_extracted: "已提取 Schema",
  examples_retrieved: "已检索示例",
  planned: "已完成规划",
  sql_generated: "已生成 SQL",
  sql_validated: "已完成校验",
  sql_repaired: "已修复 SQL",
  answer_ready: "已生成答案",
  failed: "失败"
};

const queryTypeLabels = {
  unknown: "未知",
  statistical: "统计查询",
  filtering: "筛选查询",
  sorting: "排序查询",
  aggregation: "聚合查询",
  relational: "关联查询"
};

const clarificationStatusLabels = {
  not_required: "无需澄清",
  required: "需要澄清",
  resolved: "已解决"
};

const validationStatusLabels = {
  pending: "待校验",
  passed: "通过",
  failed: "失败",
  abnormal_result: "结果异常"
};

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function localizeStage(value) {
  return stageLabels[value] || value;
}

function localizeQueryType(value) {
  return queryTypeLabels[value] || value;
}

function localizeClarificationStatus(value) {
  return clarificationStatusLabels[value] || value;
}

function localizeValidationStatus(value) {
  return validationStatusLabels[value] || value;
}

function appendTextMessage(role, content) {
  const roleLabels = {
    user: "用户",
    assistant: "助手",
    system: "系统"
  };
  const node = document.createElement("article");
  node.className = `message ${role}`;
  node.innerHTML = `
    <div class="message-body"><p>${escapeHtml(content)}</p></div>
    <div class="message-meta"><span>${roleLabels[role] || role}</span><span>${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span></div>
  `;
  conversationEl.appendChild(node);
  conversationEl.scrollTop = conversationEl.scrollHeight;
  return node;
}

function appendAssistantPayload(payload) {
  const node = document.createElement("article");
  node.className = "message assistant";

  const answer = payload.final_output?.final_answer || payload.final_response?.answer_text || "当前没有生成可展示的回答。";
  const cards = [];
  cards.push(renderFinalOutputCard(payload.final_output || {}));

  if (payload.chart_card) {
    cards.push(renderChartCard(payload.chart_card));
  }

  if (payload.clarification_options?.length) {
    cards.push(renderClarificationCard(payload.clarification_options));
  }

  if (payload.validation_report?.execution_result?.rows?.length) {
    const rows = payload.validation_report.execution_result.rows;
    const preview = rows.slice(0, 3).map((row) => Object.values(row).join(" | ")).join("\n");
    cards.push(`
      <section class="message-card">
        <h3>结果预览</h3>
        <pre>${escapeHtml(preview)}</pre>
      </section>
    `);
  }

  node.innerHTML = `
    <div class="message-body"><p>${escapeHtml(answer)}</p></div>
    <div class="message-card-group">${cards.join("")}</div>
    <div class="message-meta"><span>助手</span><span>${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span></div>
  `;
  conversationEl.appendChild(node);
  conversationEl.scrollTop = conversationEl.scrollHeight;
}

function renderFinalOutputCard(finalOutput) {
  return `
    <section class="message-card">
      <h3>统一输出</h3>
      <pre>${escapeHtml(JSON.stringify(finalOutput, null, 2))}</pre>
    </section>
  `;
}

function renderChartCard(chartCard) {
  const maxValue = Math.max(...chartCard.points.map((point) => point.value), 1);
  const rows = chartCard.points.map((point) => {
    const width = Math.max((point.value / maxValue) * 100, 8);
    return `
      <div class="chart-row">
        <span class="chart-label">${escapeHtml(point.label)}</span>
        <div class="chart-track"><div class="chart-fill" style="width:${width}%"></div></div>
        <span class="chart-value">${escapeHtml(point.value)}</span>
      </div>
    `;
  }).join("");

  return `
    <section class="message-card chart-card">
      <h3>${escapeHtml(chartCard.title)}</h3>
      <div class="chart-bars">${rows}</div>
    </section>
  `;
}

function renderClarificationCard(options) {
  const buttons = options.map((option) => `
    <button class="clarification-chip" type="button" data-clarification-query="${escapeHtml(option.query)}">
      ${escapeHtml(option.label)}
    </button>
  `).join("");
  return `
    <section class="message-card">
      <h3>补充澄清</h3>
      <div class="clarification-actions">${buttons}</div>
    </section>
  `;
}

function renderPresets() {
  presetListEl.innerHTML = "";
  state.presets.forEach((question) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "preset-chip";
    button.textContent = question;
    button.addEventListener("click", () => {
      queryInputEl.value = question;
      queryInputEl.focus();
    });
    presetListEl.appendChild(button);
  });
}

function renderDatabases(databases = [], defaultDbId = null) {
  state.availableDatabases = databases;
  if (!databases.length) {
    dbSelectEl.innerHTML = '<option value="">未发现数据库</option>';
    return;
  }

  dbSelectEl.innerHTML = databases.map((item) => {
    const selected = (state.activeDbId || defaultDbId) === item.db_id ? "selected" : "";
    return `<option value="${escapeHtml(item.db_id)}" ${selected}>${escapeHtml(item.db_id)}（${item.table_count} 张表）</option>`;
  }).join("");
  state.activeDbId = dbSelectEl.value || defaultDbId || databases[0].db_id;
}

function renderFollowUps(questions = []) {
  if (!questions.length) {
    followUpListEl.className = "follow-up-list empty-state";
    followUpListEl.textContent = "先执行一次查询，系统再推荐后续问题。";
    return;
  }

  followUpListEl.className = "follow-up-list";
  followUpListEl.innerHTML = "";
  questions.forEach((question) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "follow-up-chip";
    button.textContent = question;
    button.addEventListener("click", () => submitQuery(question));
    followUpListEl.appendChild(button);
  });
}

function renderSessionHistory(runs = []) {
  historyCountEl.textContent = `${runs.length} 次`;
  if (!runs.length) {
    sessionHistoryEl.className = "history-list empty-state";
    sessionHistoryEl.textContent = "暂无历史记录。";
    return;
  }

  sessionHistoryEl.className = "history-list";
  sessionHistoryEl.innerHTML = "";
  runs.forEach((run) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "history-item";
    button.innerHTML = `
      <strong>${escapeHtml(run.query)}</strong>
      <div class="history-meta">
        <span>${escapeHtml(localizeStage(run.stage))}</span>
        <span>${escapeHtml(run.timestamp)}</span>
      </div>
    `;
    button.addEventListener("click", () => {
      queryInputEl.value = run.query;
      queryInputEl.focus();
    });
    sessionHistoryEl.appendChild(button);
  });
}

function renderSummary(cards = []) {
  summaryCardsEl.innerHTML = "";
  cards.forEach((card) => {
    const node = document.createElement("div");
    node.className = "summary-card";
    const value = card.label === "当前阶段" ? localizeStage(card.value) : card.value;
    node.innerHTML = `<span>${escapeHtml(card.label)}</span><strong>${escapeHtml(value)}</strong>`;
    summaryCardsEl.appendChild(node);
  });
}

function renderRuntimeStatus(runtimeStatus) {
  const enabled = Boolean(runtimeStatus?.llm_enabled);
  const modelName = runtimeStatus?.model_name || "未配置";
  llmBadgeEl.textContent = enabled ? "在线模型" : "本地回退";
  llmBadgeEl.classList.toggle("live", enabled);
  runtimeModeValueEl.textContent = "真实数据库运行时";
  runtimeChannelValueEl.textContent = enabled ? "在线大模型" : "本地规则 + SQLite";
  runtimeModelValueEl.textContent = modelName;
}

function renderIntent(parsedIntent, clarification, clarificationOptions) {
  if (!parsedIntent) {
    intentPanelEl.className = "detail-stack empty-state";
    intentPanelEl.textContent = "执行查询后，这里会显示意图解析与澄清信息。";
    return;
  }

  const missing = parsedIntent.missing_slots || [];
  const slotValues = (parsedIntent.slots || []).map((slot) => `${slot.name}: ${slot.value}`);
  const clarificationButtons = (clarificationOptions || []).map((option) => `
    <button class="clarification-chip" type="button" data-clarification-query="${escapeHtml(option.query)}">
      ${escapeHtml(option.label)}
    </button>
  `).join("");

  intentPanelEl.className = "detail-stack";
  intentPanelEl.innerHTML = `
    <section class="detail-card">
      <h3>意图解析</h3>
      <div class="tag-list">
        <span class="tag">类型: ${escapeHtml(localizeQueryType(parsedIntent.query_type))}</span>
        ${(parsedIntent.target_entities || []).map((item) => `<span class="tag">实体: ${escapeHtml(item)}</span>`).join("")}
        ${(parsedIntent.metrics || []).map((item) => `<span class="tag">指标: ${escapeHtml(item)}</span>`).join("")}
      </div>
    </section>
    <section class="detail-card">
      <h3>已识别槽位</h3>
      <div class="tag-list">
        ${slotValues.length ? slotValues.map((item) => `<span class="tag">${escapeHtml(item)}</span>`).join("") : `<span class="tag">无</span>`}
      </div>
    </section>
    <section class="detail-card">
      <h3>澄清状态</h3>
      <div class="tag-list">
        <span class="tag">状态: ${escapeHtml(localizeClarificationStatus(clarification?.status || "not_required"))}</span>
        ${missing.map((item) => `<span class="tag">缺失: ${escapeHtml(item)}</span>`).join("")}
      </div>
      ${clarificationButtons ? `<div class="clarification-actions">${clarificationButtons}</div>` : ""}
    </section>
  `;
}

function renderPlanAndValidation(taskPlan, sqlCandidate, examples, validationReport) {
  if (!taskPlan && !sqlCandidate) {
    planPanelEl.className = "detail-stack empty-state";
    planPanelEl.textContent = "执行查询后，这里会显示规划步骤与校验轨迹。";
    return;
  }

  const steps = (taskPlan?.steps || []).map((step) => `<li>${escapeHtml(step.description)}</li>`).join("");
  const examplesMarkup = (examples || []).slice(0, 3).map((item) => `<span class="tag">${escapeHtml(item.question)}</span>`).join("");
  const issues = (validationReport?.issues || []).map((issue) => `<span class="tag">${escapeHtml(issue)}</span>`).join("");

  planPanelEl.className = "detail-stack";
  planPanelEl.innerHTML = `
    <section class="detail-card">
      <h3>任务规划</h3>
      <div class="tag-list">
        ${(taskPlan?.target_tables || []).map((item) => `<span class="tag">${escapeHtml(item)}</span>`).join("")}
      </div>
      <ol>${steps}</ol>
    </section>
    <section class="detail-card">
      <h3>执行校验</h3>
      <div class="tag-list">
        <span class="tag">状态: ${escapeHtml(localizeValidationStatus(validationReport?.status || "pending"))}</span>
        ${issues || '<span class="tag">无异常</span>'}
      </div>
    </section>
    <section class="detail-card">
      <h3>检索参考</h3>
      <div class="tag-list">${examplesMarkup || '<span class="tag">无</span>'}</div>
    </section>
  `;
}

function renderResultsTab(finalResponse, validationReport, chartCard) {
  const execution = validationReport?.execution_result;
  if (!execution?.rows?.length) {
    resultTabEl.innerHTML = `
      <div class="detail-stack">
        <section class="detail-card">
          <h3>助手回答</h3>
          <p>${escapeHtml(finalResponse?.answer_text || "当前暂无结果。")}</p>
        </section>
      </div>
    `;
    return;
  }

  const header = execution.columns.map((column) => `<th>${escapeHtml(column)}</th>`).join("");
  const rows = execution.rows.map((row) => {
    const cells = execution.columns.map((column) => `<td>${escapeHtml(row[column])}</td>`).join("");
    return `<tr>${cells}</tr>`;
  }).join("");

  const chartMarkup = chartCard ? renderChartCard(chartCard) : "";
  resultTabEl.innerHTML = `
    <div class="detail-stack">
      <section class="detail-card">
        <h3>助手回答</h3>
        <p>${escapeHtml(finalResponse?.answer_text || "")}</p>
      </section>
      ${chartMarkup}
      <section class="detail-card">
        <h3>结果表格</h3>
        <table>
          <thead><tr>${header}</tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </section>
    </div>
  `;
}

function renderSqlTab(finalOutput, sqlCandidate, finalResponse) {
  const relatedSchema = finalOutput?.related_schema || {};
  const schemaTableMarkup = (relatedSchema.tables || []).map((table) => `
    <section class="detail-card">
      <h3>${escapeHtml(table.name)}</h3>
      <div class="tag-list">
        ${(table.columns || []).map((column) => `<span class="tag">${escapeHtml(column)}</span>`).join("") || '<span class="tag">无列信息</span>'}
      </div>
    </section>
  `).join("");
  sqlTabEl.innerHTML = `
    <div class="detail-stack">
      <section class="detail-card">
        <h3>生成 / 执行 SQL</h3>
        <pre>${escapeHtml(finalOutput?.generated_sql || finalResponse?.sql || sqlCandidate?.sql || "当前尚未生成 SQL。")}</pre>
      </section>
      <section class="detail-card">
        <h3>相关 Schema</h3>
        <div class="tag-list">
          ${(relatedSchema.join_paths || []).map((item) => `<span class="tag">${escapeHtml(item)}</span>`).join("") || '<span class="tag">无 Join 路径</span>'}
        </div>
      </section>
      ${schemaTableMarkup || '<section class="detail-card"><h3>相关表</h3><div class="tag-list"><span class="tag">无</span></div></section>'}
      <section class="detail-card">
        <h3>推理摘要</h3>
        <p>${escapeHtml(finalResponse?.reasoning_summary || sqlCandidate?.reasoning || "当前暂无摘要。")}</p>
      </section>
    </div>
  `;
}

function setActiveTab(tabName) {
  tabButtons.forEach((button) => {
    const active = button.dataset.tab === tabName;
    button.classList.toggle("active", active);
  });
  resultTabEl.classList.toggle("hidden", tabName !== "results");
  sqlTabEl.classList.toggle("hidden", tabName !== "sql");
}

async function submitQuery(query) {
  appendTextMessage("user", query);
  const progressNode = appendTextMessage("system", "正在进行意图解析、规划、SQL 生成与执行校验...");
  submitButtonEl.disabled = true;

  try {
    const response = await fetch("/api/query", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        query,
        session_id: state.sessionId,
        db_id: dbSelectEl.value || state.activeDbId
      })
    });

    const payload = await response.json();
    progressNode.remove();

    if (!response.ok) {
      appendTextMessage("assistant", payload.error || "请求失败。");
      return;
    }

    state.lastPayload = payload;
    state.activeDbId = payload.active_db_id || state.activeDbId;
    if (payload.available_databases?.length) {
      renderDatabases(payload.available_databases, payload.active_db_id);
    }
    renderRuntimeStatus(payload.runtime_status);
    appendAssistantPayload(payload);
    renderSummary(payload.summary_cards || []);
    renderIntent(payload.parsed_intent, payload.clarification_decision, payload.clarification_options);
    renderPlanAndValidation(payload.task_plan, payload.sql_candidate, payload.retrieved_examples, payload.validation_report);
    renderResultsTab(payload.final_response, payload.validation_report, payload.chart_card);
    renderSqlTab(payload.final_output, payload.sql_candidate, payload.final_response);
    renderFollowUps(payload.recommended_questions || []);
    renderSessionHistory(payload.session_history || []);
    setActiveTab("results");
  } catch (error) {
    progressNode.remove();
    appendTextMessage("assistant", "后端请求失败，请确认 SRSA 服务已经启动。");
  } finally {
    submitButtonEl.disabled = false;
  }
}

async function loadDatabases() {
  try {
    const response = await fetch("/api/databases");
    const payload = await response.json();
    renderDatabases(payload.databases || [], payload.default_db_id || null);
  } catch (error) {
    dbSelectEl.innerHTML = '<option value="">不可用</option>';
  }
}

async function loadHealth() {
  try {
    const response = await fetch("/api/health");
    const payload = await response.json();
    renderRuntimeStatus(payload.runtime_status || {});
  } catch (error) {
    renderRuntimeStatus({ llm_enabled: false, model_name: "不可用" });
  }
}

async function loadExamples() {
  try {
    const response = await fetch("/api/examples");
    const payload = await response.json();
    state.presets = payload.examples || [];
    renderPresets();
  } catch (error) {
    state.presets = [
      "我们有多少歌手？",
      "请列出最近的歌手"
    ];
    renderPresets();
  }
}

queryFormEl.addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = queryInputEl.value.trim();
  if (!query) {
    return;
  }
  queryInputEl.value = "";
  await submitQuery(query);
});

document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-clarification-query]");
  if (button) {
    await submitQuery(button.dataset.clarificationQuery);
  }
});

tabButtons.forEach((button) => {
  button.addEventListener("click", () => setActiveTab(button.dataset.tab));
});

loadHealth();
loadDatabases();
loadExamples();
renderSummary([
  { label: "当前阶段", value: "idle" },
  { label: "模型通道", value: "检测中" },
  { label: "在线模型", value: "未检测" },
  { label: "检索示例数", value: "0" },
  { label: "修复轮次", value: "0" }
]);
renderFollowUps([]);
renderSessionHistory([]);
appendTextMessage("assistant", "SRSA 已就绪。你可以直接点击示例问题，或者输入自己的问题开始查询。");
