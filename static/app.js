const $ = (id) => document.getElementById(id);
function escapeHtml(value) { return String(value).replace(/[&<>"']/g, (char) => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;" }[char])); }
function escapeAttr(value) { return escapeHtml(value).replace(/`/g,"&#96;"); }
function safeFilename(value) { return String(value).toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"") || "project"; }
function cryptoId(prefix) { return `${prefix}-${crypto.randomUUID ? crypto.randomUUID().slice(0,8) : Math.random().toString(36).slice(2,10)}`; }
const samples = {
  vague: "We need a modern, clean website for our consulting business. It should be simple and professional. We need it quickly, but the budget is affordable.",
  conflict: "Build a web app with login and a dashboard. The client wants a simple interface, but the team is asking for 20 screens. We need it ASAP. There is no fixed budget.",
  ecommerce: "Project is called Northstar Shop. Build an e-commerce website with 8 product pages and a shopping cart. Budget is $12,500 USD. Deadline is December 18, 2026. Payments through Stripe. Our team will provide the copy and images."
};

let analysis = null;
let filter = "All";
let replyHistory = [];
let currentReplyResult = null;
let draftTimer = null;
const STORAGE_KEY = "briefready-workspace";

function toast(message) {
  const el = $("toast");
  if (!el) return;
  el.textContent = message;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2200);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (_) {
    const area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
    return true;
  }
}

function setLoading(loading) {
  $("analyzeBtn").disabled = loading;
  $("analyzeBtn").querySelector(".spinner").hidden = !loading;
  $("analyzeBtn").querySelector(".button-text").textContent = loading ? "Analyzing…" : "Analyze Request";
}

$("sampleSelect").addEventListener("change", (event) => {
  if (samples[event.target.value]) $("requestText").value = samples[event.target.value];
  persistState();
});

$("resetBtn").addEventListener("click", () => {
  $("requestText").value = "";
  $("sampleSelect").value = "";
  $("auditArea").hidden = true;
  if ($("acceptPanel")) $("acceptPanel").hidden = true;
  analysis = null;
  ["projectTitle","overview","confirmedScope","timeline","budget","contentOwnership","definitionDone","responsiveRequirements","designPreferences"].forEach((id) => $(id).value = "");
  $("projectTitle").value = "Untitled Project";
  $("timeline").value = "To be confirmed";
  $("budget").value = "To be confirmed";
  $("contentOwnership").value = "To be confirmed";
  $("definitionDone").value = "To be confirmed";
  $("responsiveRequirements").value = "To be confirmed";
  $("designPreferences").value = "To be confirmed";
  $("deliverablesList").innerHTML = "";
  $("questionsList").innerHTML = "";
  $("clientReply").value = "";
  $("replyResults").hidden = true;
  $("replyHistory").innerHTML = "";
  replyHistory = [];
  currentReplyResult = null;
  localStorage.removeItem(STORAGE_KEY);
  localStorage.removeItem("briefready-draft");
  $("saveIndicator").textContent = "New draft";
  updateCounts();
  switchTab("brief");
});

$("requestText").addEventListener("input", persistState);
$("clientReply").addEventListener("input", persistState);

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === name));
  document.querySelectorAll(".tab-content").forEach((tab) => tab.classList.remove("active"));
  $(name + "Tab").classList.add("active");
}

document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => switchTab(tab.dataset.tab)));

$("analyzeBtn").addEventListener("click", async () => {
  const text = $("requestText").value.trim();
  if (!text) { $("errorBox").textContent = "Paste a client request before analyzing."; $("errorBox").hidden = false; return; }
  $("errorBox").hidden = true;
  setLoading(true);
  try {
    const response = await fetch("/api/analyze", { method:"POST", headers:{ "Content-Type":"application/json" }, body:JSON.stringify({ request_text:text }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Analysis failed.");
    analysis = data;
    showAcceptPanel();
  } catch (error) {
    $("errorBox").textContent = error.message;
    $("errorBox").hidden = false;
  } finally {
    setLoading(false);
  }
});

function showAcceptPanel() {
  const unclear = analysis.items.filter((item) => item.status === "Unclear");
  const missing = analysis.items.filter((item) => item.status === "Missing");
  const total = unclear.length + missing.length;
  $("acceptSummary").textContent = total
    ? `${unclear.length} unclear and ${missing.length} missing items need your attention.`
    : "All requirements are confirmed. You can proceed immediately.";
  const list = $("acceptIssueList");
  list.innerHTML = "";
  [...unclear, ...missing].slice(0, 6).forEach((item) => {
    const li = document.createElement("li");
    li.innerHTML = `<span class="status ${item.status.toLowerCase()}">${item.status}</span> ${escapeHtml(item.summary)}`;
    list.appendChild(li);
  });
  if (total > 6) {
    const li = document.createElement("li");
    li.textContent = `…and ${total - 6} more. See the Requirements Audit below.`;
    li.style.color = "var(--muted)";
    list.appendChild(li);
  }
  $("acceptPanel").hidden = false;
  $("auditArea").hidden = true;
  $("acceptPanel").scrollIntoView({ behavior: "smooth", block: "start" });
}

$("acceptProceedBtn").addEventListener("click", () => {
  $("acceptPanel").hidden = true;
  renderAnalysis();
});

$("reviewFirstBtn").addEventListener("click", () => {
  $("acceptPanel").hidden = true;
  renderAnalysis();
  setTimeout(() => $("requirementsList").scrollIntoView({ behavior: "smooth", block: "start" }), 80);
});

function renderAnalysis() {
  const ap = $("acceptPanel");
  if (ap) ap.hidden = true;
  $("auditArea").hidden = false;
  $("charCount").textContent = `${analysis.original_text.length} characters`;
  renderEvidence();
  renderConflicts();
  renderRequirements();
  renderBrief();
  renderDeliverables();
  renderQuestions();
  renderReplyResults();
  renderReplyHistory();
  updateCounts();
  persistState();
}

function renderRequirements() {
  const list = $("requirementsList");
  list.innerHTML = "";
  const items = analysis.items.filter((item) => filter === "All" || item.status === filter);
  items.forEach((item) => {
    const card = document.createElement("article");
    card.className = `requirement-card ${item.status.toLowerCase()}`;
    card.id = `audit-${item.id}`;
    card.tabIndex = -1;
    card.innerHTML = `
      <div class="card-top"><div class="card-summary">${escapeHtml(item.summary)}${item.quote_verified ? '<span class="verified-label" title="Quote verified against the ' + (item.quote_source === "client_reply" ? "client reply" : "original request") + '">🛡 Verified ' + (item.quote_source === "client_reply" ? "Reply " : "") + 'Quote</span>' : (item.quote ? '<span class="unverified-label" title="Quote could not be verified verbatim">⚠ Unverified quote</span>' : "")}</div><span class="status ${item.status.toLowerCase()}">${item.status}</span></div>
      ${item.quote ? `<p class="quote">${escapeHtml(item.quote)}</p>` : ""}
      <p class="reason">${escapeHtml(item.reason)}</p>
      <div class="card-actions">
        ${item.status !== "Confirmed" ? `<button data-action="Confirmed" data-id="${item.id}">Mark confirmed</button>` : ""}
        ${item.status !== "Unclear" ? `<button data-action="Unclear" data-id="${item.id}">Mark unclear</button>` : ""}
        ${item.status !== "Missing" ? `<button data-action="Missing" data-id="${item.id}">Mark missing</button>` : ""}
      </div>`;
    list.appendChild(card);
    card.addEventListener("mouseenter", () => highlightEvidence(item.id, false));
    card.addEventListener("click", (event) => {
      if (event.target.closest(".card-actions")) return;
      highlightEvidence(item.id, true);
    });
  });
  list.querySelectorAll("[data-action]").forEach((button) => button.addEventListener("click", () => {
    const item = analysis.items.find((entry) => entry.id === button.dataset.id);
    item.status = button.dataset.action;
    if (item.status === "Missing") { item.quote = null; item.quote_verified = false; }
    renderEvidence();
    renderRequirements();
    saveDraft();
  }));
}

function renderEvidence() {
  const original = analysis.original_text || "";
  const lower = original.toLowerCase();
  const ranges = [];
  analysis.items.filter((item) => item.quote_verified && item.quote && item.status !== "Missing").forEach((item) => {
    const needle = item.quote.toLowerCase();
    let start = 0;
    while (needle && (start = lower.indexOf(needle, start)) !== -1) {
      ranges.push({ start, end:start + needle.length, id:item.id, status:item.status });
      start += needle.length;
    }
  });
  ranges.sort((a, b) => a.start - b.start || b.end - a.end);
  const groups = [];
  ranges.forEach((range) => {
    const same = groups.find((group) => group.start === range.start && group.end === range.end);
    if (same) {
      same.ids.push(range.id);
      if (range.status === "Unclear") same.status = "Unclear";
    } else groups.push({ ...range, ids:[range.id] });
  });
  let html = "";
  let cursor = 0;
  groups.forEach((group) => {
    if (group.start < cursor) return;
    html += escapeHtml(original.slice(cursor, group.start));
    html += `<mark class="evidence-${group.status.toLowerCase()}" data-item-ids="${escapeAttr(group.ids.join("|"))}">${escapeHtml(original.slice(group.start, group.end))}</mark>`;
    cursor = group.end;
  });
  html += escapeHtml(original.slice(cursor));
  $("originalText").innerHTML = html;
  $("originalText").querySelectorAll("mark").forEach((mark) => mark.addEventListener("click", () => {
    const id = mark.dataset.itemIds.split("|")[0];
    if (filter !== "All") {
      filter = "All";
      document.querySelectorAll(".filter").forEach((button) => button.classList.toggle("active", button.dataset.filter === "All"));
      renderRequirements();
    }
    focusAuditItem(id);
  }));
}

function highlightEvidence(itemId, focusCard) {
  const mark = $("originalText").querySelector(`mark[data-item-ids~="${CSS.escape(itemId)}"]`)
    || Array.from($("originalText").querySelectorAll("mark")).find((entry) => entry.dataset.itemIds.split("|").includes(itemId));
  if (!mark) return;
  mark.scrollIntoView({ behavior:"smooth", block:"center" });
  mark.classList.remove("evidence-pulse");
  void mark.offsetWidth;
  mark.classList.add("evidence-pulse");
  if (focusCard) focusAuditItem(itemId);
}

function focusAuditItem(itemId) {
  if (filter !== "All") {
    filter = "All";
    document.querySelectorAll(".filter").forEach((button) => button.classList.toggle("active", button.dataset.filter === "All"));
    renderRequirements();
  }
  const card = document.getElementById(`audit-${itemId}`);
  if (!card) return;
  card.scrollIntoView({ behavior:"smooth", block:"center" });
  card.focus({ preventScroll:true });
  card.classList.add("audit-focused");
  setTimeout(() => card.classList.remove("audit-focused"), 1700);
}

function renderConflicts() {
  const banner = $("conflictBanner");
  const conflicts = analysis.conflicts || [];
  banner.hidden = conflicts.length === 0;
  banner.innerHTML = conflicts.length ? `<h3>⚠ Conflict detected — clarify before confirming scope</h3>${conflicts.map((conflict) => `
    <p><strong>${escapeHtml(conflict.title)}</strong> — ${escapeHtml(conflict.explanation)}</p>
    <div class="conflict-quotes"><div class="conflict-quote">“${escapeHtml(conflict.first_quote)}”</div><div class="conflict-quote">“${escapeHtml(conflict.second_quote)}”</div></div>
  `).join("")}` : "";
}

document.querySelectorAll(".filter").forEach((button) => button.addEventListener("click", () => {
  filter = button.dataset.filter;
  document.querySelectorAll(".filter").forEach((entry) => entry.classList.toggle("active", entry === button));
  renderRequirements();
}));

function renderBrief() {
  const brief = analysis.draft_brief;
  $("projectTitle").value = brief.project_title;
  $("projectType").value = brief.project_type;
  $("overview").value = brief.overview;
  $("confirmedScope").value = brief.confirmed_scope.join("\n");
  $("timeline").value = brief.timeline;
  $("budget").value = brief.budget;
  $("contentOwnership").value = brief.content_responsibility;
  $("definitionDone").value = brief.definition_of_done;
  $("responsiveRequirements").value = brief.responsive_requirements || "To be confirmed";
  $("designPreferences").value = brief.design_preferences || "To be confirmed";
  highlightUnconfirmed();
}

function highlightUnconfirmed() {
  ["timeline","budget","contentOwnership","definitionDone","responsiveRequirements","designPreferences"].forEach((id) => $(id).classList.toggle("unconfirmed", $(id).value.includes("To be confirmed")));
  [$("projectTitle")].forEach((el) => el.classList.toggle("unconfirmed", el.value === "Untitled Project"));
}

["timeline","budget","contentOwnership","definitionDone","responsiveRequirements","designPreferences","projectTitle","overview","confirmedScope"].forEach((id) => $(id).addEventListener("input", () => { highlightUnconfirmed(); saveDraft(); }));
$("projectType").addEventListener("change", saveDraft);

function briefMarkdown() {
  const scope = $("confirmedScope").value.split("\n").filter(Boolean).map((line) => `- ${line}`).join("\n");
  return `# ${$("projectTitle").value}\n\n**Project Type:** ${$("projectType").value}\n\n## Overview\n${$("overview").value}\n\n## Confirmed Scope\n${scope || "- To be confirmed"}\n\n## Timeline\n${$("timeline").value}\n\n## Budget\n${$("budget").value}\n\n## Content Ownership\n${$("contentOwnership").value}\n\n## Definition of Done\n${$("definitionDone").value}\n\n## Responsive Requirements\n${$("responsiveRequirements").value}\n\n## Design Preferences\n${$("designPreferences").value}\n`;
}

$("copyBrief").addEventListener("click", async () => { await copyText(briefMarkdown()); toast("Brief copied"); });
$("downloadBrief").addEventListener("click", () => {
  const blob = new Blob([briefMarkdown()], { type:"text/markdown" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${safeFilename($("projectTitle").value)}-brief.md`;
  link.click();
  URL.revokeObjectURL(url);
});

function renderDeliverables() {
  const list = $("deliverablesList");
  list.innerHTML = "";
  analysis.deliverables.forEach((item) => {
    const row = document.createElement("div");
    row.className = `deliverable-row ${item.completed ? "done" : ""}`;
    row.innerHTML = `<input type="checkbox" ${item.completed ? "checked" : ""}><input type="text" value="${escapeAttr(item.task)}"><button class="icon-button" title="Delete">×</button>`;
    const checkbox = row.querySelector("input[type=checkbox]");
    const task = row.querySelector("input[type=text]");
    checkbox.addEventListener("change", () => { item.completed = checkbox.checked; row.classList.toggle("done", item.completed); saveDraft(); });
    task.addEventListener("input", () => { item.task = task.value; saveDraft(); });
    row.querySelector("button").addEventListener("click", () => { analysis.deliverables = analysis.deliverables.filter((entry) => entry.id !== item.id); renderDeliverables(); saveDraft(); });
    list.appendChild(row);
  });
  updateCounts();
}
$("addDeliverable").addEventListener("click", () => {
  if (!analysis) analysis = { deliverables:[], questions:[], items:[], draft_brief:{} };
  analysis.deliverables.push({ id:cryptoId("task"), task:"New deliverable", completed:false });
  renderDeliverables(); saveDraft();
});
$("copyChecklist").addEventListener("click", async () => {
  const text = analysis ? analysis.deliverables.map((item) => `- [${item.completed ? "x" : " "}] ${item.task}`).join("\n") : "";
  await copyText(text); toast("Checklist copied");
});

function renderQuestions() {
  const list = $("questionsList");
  list.innerHTML = "";
  analysis.questions.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "question-row";
    row.innerHTML = `<span class="question-number">${index + 1}</span><textarea>${escapeHtml(item.question)}</textarea><div class="question-controls"><button title="Move up">↑</button><button title="Move down">↓</button><button title="Delete">×</button></div>`;
    const textarea = row.querySelector("textarea");
    textarea.addEventListener("input", () => { item.question = textarea.value; saveDraft(); });
    const [up, down, remove] = row.querySelectorAll("button");
    up.addEventListener("click", () => moveQuestion(index, -1));
    down.addEventListener("click", () => moveQuestion(index, 1));
    remove.addEventListener("click", () => { analysis.questions.splice(index,1); renderQuestions(); saveDraft(); });
    list.appendChild(row);
  });
  updateCounts();
}

$("processReply").addEventListener("click", async () => {
  const clientReply = $("clientReply").value.trim();
  if (!analysis) {
    $("replyError").textContent = "Analyze a client request before processing a reply.";
    $("replyError").hidden = false;
    return;
  }
  if (!clientReply) {
    $("replyError").textContent = "Paste the client's reply first.";
    $("replyError").hidden = false;
    return;
  }
  if (replyHistory[0]?.reply === clientReply) {
    toast("This reply was already processed. Review its existing proposals below.");
    return;
  }
  $("replyError").hidden = true;
  $("processReply").disabled = true;
  $("processReply").textContent = "Processing…";
  try {
    const response = await fetch("/api/update-from-reply", {
      method:"POST",
      headers:{ "Content-Type":"application/json" },
      body:JSON.stringify({
        original_request:analysis.original_text,
        current_brief:analysis.draft_brief,
        current_items:analysis.items,
        client_reply:clientReply
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not process the reply.");
    currentReplyResult = data;
    currentReplyResult.decisions = data.proposals.map(() => "pending");
    currentReplyResult.newDeliverablesDecision = data.new_deliverables.length ? "pending" : "none";
    const hasReviewableChanges = data.proposals.length || data.new_deliverables.length;
    replyHistory.unshift({
      reply:clientReply, processed_at:new Date().toISOString(), status:hasReviewableChanges ? "Awaiting review" : "No proposals",
      accepted:0, rejected:0, proposals:data.proposals,
      decisions:currentReplyResult.decisions.slice(),
      new_deliverables:data.new_deliverables,
      new_deliverables_decision:currentReplyResult.newDeliverablesDecision,
      still_unresolved:data.still_unresolved
    });
    renderReplyResults();
    renderReplyHistory();
    persistState();
  } catch (error) {
    $("replyError").textContent = error.message;
    $("replyError").hidden = false;
  } finally {
    $("processReply").disabled = false;
    $("processReply").textContent = "Process Client Reply";
  }
});

function renderReplyResults() {
  const area = $("replyResults");
  if (!currentReplyResult) { area.hidden = true; return; }
  area.hidden = false;
  const root = $("replyProposals");
  root.innerHTML = "";
  currentReplyResult.proposals.forEach((proposal, index) => {
    const decision = currentReplyResult.decisions[index] || "pending";
    const card = document.createElement("article");
    card.className = `reply-diff ${decision === "rejected" ? "reply-rejected" : ""}`;
    card.innerHTML = `<div class="reply-diff-title">${escapeHtml(proposal.field_or_item_name)}${proposal.quote_verified ? '<span class="verified-label"> · 🛡 Verified reply quote</span>' : '<span class="unverified-label"> · ⚠ Unverified</span>'}</div>
      <div class="reply-diff-values"><div class="reply-diff-value"><strong>Before</strong><br>${formatProposalText(proposal.previous_value)}</div><div class="reply-diff-value after"><strong>Proposed</strong><br>${formatProposalText(proposal.proposed_value)}</div></div>
      <blockquote>“${escapeHtml(proposal.reply_quote)}”</blockquote>
      <div class="reply-actions">${decision === "pending" ? `<button class="button primary" data-accept="${index}">Accept</button><button class="button ghost" data-reject="${index}">Reject</button>` : `<span class="status ${decision === "accepted" ? "confirmed" : "missing"}">${decision === "accepted" ? "Accepted" : "Rejected"}</span>`}</div>`;
    root.appendChild(card);
  });
  if (currentReplyResult.new_deliverables.length) {
    const accepted = currentReplyResult.newDeliverablesDecision === "accepted";
    const rejected = currentReplyResult.newDeliverablesDecision === "rejected";
    const card = document.createElement("article");
    card.className = `reply-diff ${rejected ? "reply-rejected" : ""}`;
    card.innerHTML = `<div class="reply-diff-title">New deliverables from reply <span class="verified-label"> · 🛡 Exact reply text</span></div>
      <div class="reply-diff-values"><div class="reply-diff-value"><strong>Before</strong><br>No added tasks</div><div class="reply-diff-value after"><strong>Proposed</strong><br>${currentReplyResult.new_deliverables.map(escapeHtml).join("<br>")}</div></div>
      <blockquote>“${currentReplyResult.new_deliverables.map(escapeHtml).join("”<br>“")}”</blockquote>
      <div class="reply-actions">${!accepted && !rejected ? '<button class="button primary" data-accept-new>Accept</button><button class="button ghost" data-reject-new>Reject</button>' : `<span class="status ${accepted ? "confirmed" : "missing"}">${accepted ? "Accepted" : "Rejected"}</span>`}</div>`;
    root.appendChild(card);
  }
  const unresolved = $("unresolvedList");
  const emptyState = $("replyEmptyState");
  emptyState.hidden = currentReplyResult.proposals.length > 0 || currentReplyResult.new_deliverables.length > 0;
  emptyState.textContent = "No specific, verifiable requirement updates were found in this reply. The brief is unchanged; review the unresolved requirements below.";
  unresolved.innerHTML = currentReplyResult.still_unresolved.length
    ? currentReplyResult.still_unresolved.map((entry) => `<li>${escapeHtml(entry)}</li>`).join("")
    : "<li>No unresolved items detected in the current checklist.</li>";
  root.querySelectorAll("[data-accept]").forEach((button) => button.addEventListener("click", () => decideProposal(Number(button.dataset.accept), true)));
  root.querySelectorAll("[data-reject]").forEach((button) => button.addEventListener("click", () => decideProposal(Number(button.dataset.reject), false)));
  root.querySelector("[data-accept-new]")?.addEventListener("click", () => decideNewDeliverables(true));
  root.querySelector("[data-reject-new]")?.addEventListener("click", () => decideNewDeliverables(false));
  const pending = currentReplyResult.decisions.some((decision) => decision === "pending") || currentReplyResult.newDeliverablesDecision === "pending";
  $("acceptAll").hidden = !pending;
}

function decideProposal(index, accept) {
  const proposal = currentReplyResult.proposals[index];
  if (!proposal || !proposal.quote_verified) return;
  currentReplyResult.decisions[index] = accept ? "accepted" : "rejected";
  if (accept) applyProposal(proposal);
  refreshReplyUnresolved();
  updateReplyHistoryDecision(accept);
  saveDraft();
  renderAnalysis();
  renderReplyResults();
  persistState();
}

function applyProposal(proposal) {
  const targetMap = {
    timeline:"timeline", budget:"budget",
    content_responsibility:"contentOwnership", definition_of_done:"definitionDone",
    responsive_requirements:"responsiveRequirements",
    design_preferences:"designPreferences"
  };
  if (targetMap[proposal.target_field]) {
    $(targetMap[proposal.target_field]).value = proposal.proposed_value;
  } else if (proposal.target_field === "confirmed_scope" || proposal.target_field === "features") {
    const current = $("confirmedScope").value.split("\n").filter(Boolean);
    const additions = proposal.proposed_value.split("\n").map((value) => value.trim()).filter(Boolean);
    additions.forEach((value) => {
      if (!current.some((entry) => entry.toLowerCase() === value.toLowerCase())) current.push(value);
    });
    $("confirmedScope").value = current.join("\n");
    appendNewDeliverables(additions);
  }
  const categoryByTarget = {
    timeline:"Timeline", budget:"Budget", confirmed_scope:"Deliverable",
    features:"Feature", responsive_requirements:"Design & UX",
    content_responsibility:"Content & Assets", definition_of_done:"Definition of Done",
    design_preferences:"Design & UX"
  };
  let item = analysis.items.find((entry) => entry.id === proposal.related_item_id);
  if (!item) {
    item = {
      id:cryptoId("req"), category:proposal.requirement_category || categoryByTarget[proposal.target_field] || "Feature",
      summary:"", status:"Missing", quote:null, quote_verified:false, reason:""
    };
    analysis.items.push(item);
  }
  item.status = "Confirmed";
  item.quote = proposal.reply_quote;
  item.quote_verified = true;
  item.quote_source = "client_reply";
  item.reason = "Confirmed by an explicitly accepted answer from the client.";
  item.summary = `${proposal.field_or_item_name}: ${proposal.proposed_value.replace(/\n/g, ", ")}`;
  analysis.questions = analysis.questions.filter((question) => question.related_item_id !== item.id);
  highlightUnconfirmed();
}

function appendNewDeliverables(tasks) {
  tasks.forEach((task) => {
    if (!analysis.deliverables.some((item) => item.task.toLowerCase() === task.toLowerCase())) {
      analysis.deliverables.push({ id:cryptoId("task"), task, completed:false });
    }
  });
  renderDeliverables();
}

function refreshReplyUnresolved() {
  currentReplyResult.still_unresolved = analysis.items
    .filter((item) => item.status === "Missing" || item.status === "Unclear")
    .map((item) => item.summary);
  if (replyHistory.length) replyHistory[0].still_unresolved = currentReplyResult.still_unresolved.slice();
}

function formatProposalText(value) {
  return escapeHtml(value).replace(/\n/g, "<br>");
}

function decideNewDeliverables(accept) {
  currentReplyResult.newDeliverablesDecision = accept ? "accepted" : "rejected";
  if (accept) appendNewDeliverables(currentReplyResult.new_deliverables);
  updateReplyHistoryDecision(accept);
  renderReplyResults();
  persistState();
}

$("acceptAll").addEventListener("click", () => {
  currentReplyResult.proposals.forEach((proposal, index) => {
    if ((currentReplyResult.decisions[index] || "pending") === "pending" && proposal.quote_verified) {
      currentReplyResult.decisions[index] = "accepted";
      applyProposal(proposal);
      updateReplyHistoryDecision(true);
    }
  });
  if (currentReplyResult.newDeliverablesDecision === "pending") {
    currentReplyResult.newDeliverablesDecision = "accepted";
    appendNewDeliverables(currentReplyResult.new_deliverables);
    updateReplyHistoryDecision(true);
  }
  refreshReplyUnresolved();
  saveDraft();
  renderAnalysis();
  renderReplyResults();
  persistState();
});

function updateReplyHistoryDecision(accepted) {
  if (!replyHistory.length) return;
  const entry = replyHistory[0];
  entry.accepted += accepted ? 1 : 0;
  entry.rejected += accepted ? 0 : 1;
  entry.decisions = currentReplyResult.decisions.slice();
  entry.new_deliverables_decision = currentReplyResult.newDeliverablesDecision;
  const pending = currentReplyResult.decisions.some((decision) => decision === "pending")
    || currentReplyResult.newDeliverablesDecision === "pending";
  entry.status = entry.accepted || entry.rejected
    ? (pending ? "Review in progress" : "Reviewed")
    : (pending ? "Awaiting review" : "No proposals");
}

function renderReplyHistory() {
  const container = $("replyHistory");
  if (!replyHistory.length) { container.innerHTML = ""; return; }
  container.innerHTML = `<h3>Reply history</h3>${replyHistory.map((entry) => `<div class="reply-history-entry"><strong>${escapeHtml(entry.status)}</strong> · ${escapeHtml(new Date(entry.processed_at).toLocaleString())} · ${entry.accepted} accepted, ${entry.rejected} rejected<br>${escapeHtml(entry.reply.slice(0, 180))}${entry.reply.length > 180 ? "…" : ""}</div>`).join("")}`;
}

function moveQuestion(index, delta) {
  const next = index + delta;
  if (next < 0 || next >= analysis.questions.length) return;
  [analysis.questions[index], analysis.questions[next]] = [analysis.questions[next], analysis.questions[index]];
  analysis.questions.forEach((item, i) => item.priority = i + 1);
  renderQuestions(); saveDraft();
}
$("copyEmail").addEventListener("click", async () => {
  const questions = analysis ? analysis.questions.map((item, i) => `${i + 1}. ${item.question}`).join("\n") : "";
  const text = `Hi,\n\nBefore we proceed, could you please clarify the following points?\n\n${questions}\n\nThank you,\n`;
  await copyText(text); toast("Email draft copied");
});

function updateCounts() {
  const dc = $("deliverableCount");
  const qc = $("questionCount");
  if (dc) dc.textContent = analysis?.deliverables?.length || 0;
  if (qc) qc.textContent = analysis?.questions?.length || 0;
}

function saveDraft() {
  const titleEl = $("projectTitle");
  if (analysis && titleEl) {
    analysis.draft_brief = {
      project_title: titleEl.value,
      project_type: $("projectType").value,
      overview: $("overview").value,
      confirmed_scope: $("confirmedScope").value.split("\n").filter(Boolean),
      timeline: $("timeline").value,
      budget: $("budget").value,
      content_responsibility: $("contentOwnership").value,
      definition_of_done: $("definitionDone").value,
      responsive_requirements: $("responsiveRequirements").value,
      design_preferences: $("designPreferences").value
    };
    updateCounts();
  }
  persistState();
}

function persistState() {
  if (!window.localStorage) return;
  const titleEl = $("projectTitle");
  if (analysis && titleEl && titleEl.value !== undefined) {
    analysis.draft_brief = {
      project_title: titleEl.value,
      project_type: $("projectType").value,
      overview: $("overview").value,
      confirmed_scope: $("confirmedScope").value.split("\n").filter(Boolean),
      timeline: $("timeline").value,
      budget: $("budget").value,
      content_responsibility: $("contentOwnership").value,
      definition_of_done: $("definitionDone").value,
      responsive_requirements: $("responsiveRequirements").value,
      design_preferences: $("designPreferences").value
    };
  }
  const state = {
    analysis,
    request_text: $("requestText") ? $("requestText").value : "",
    client_reply: $("clientReply") ? $("clientReply").value : "",
    reply_history: replyHistory,
    reply_result: currentReplyResult
  };
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch(_) {}
  const si = $("saveIndicator");
  if (si) { si.textContent = "Draft saved locally"; si.classList.add("saved"); }
}


try {
  const persisted = JSON.parse(localStorage.getItem(STORAGE_KEY));
  if (persisted && Object.prototype.hasOwnProperty.call(persisted, "analysis")) {
    analysis = persisted.analysis;
    if ($("requestText")) $("requestText").value = persisted.request_text || (analysis && analysis.original_text) || "";
    if ($("clientReply")) $("clientReply").value = persisted.client_reply || "";
    replyHistory = persisted.reply_history || [];
    currentReplyResult = persisted.reply_result || null;
  } else {
    const legacy = JSON.parse(localStorage.getItem("briefready-draft"));
    if (legacy && legacy.original_text) {
      analysis = legacy;
      if ($("requestText")) $("requestText").value = legacy.original_text;
    }
  }
  if (analysis && analysis.original_text) renderAnalysis();
  else persistState();
} catch (_) {
  persistState();
}
