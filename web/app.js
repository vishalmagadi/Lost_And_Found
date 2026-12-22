const pageContent = document.querySelector("#page-content");
const toast = document.querySelector("#toast");
const breadcrumbCurrent = document.querySelector("#breadcrumb-current");
const globalSearch = document.querySelector("#global-search");

const state = {
  page: "dashboard",
  items: [],
  matches: [],
  reunited: 0,
  search: "",
  typeFilter: "All",
  statusFilter: "All",
};

const categories = ["Accessories", "Bags", "Books & stationery", "Clothing", "Electronics", "ID & documents", "Keys", "Other", "Sports", "Water bottles"];
const itemIcons = {
  Accessories: "✦",
  Bags: "▱",
  "Books & stationery": "▤",
  Clothing: "♧",
  Electronics: "⌁",
  "ID & documents": "▣",
  Keys: "⌘",
  Other: "✧",
  Sports: "◉",
  "Water bottles": "◌",
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function iconFor(category) {
  return itemIcons[category] || "✧";
}

function prettyDate(dateString) {
  if (!dateString) return "Date not provided";
  const date = new Date(`${dateString}T00:00:00`);
  return Number.isNaN(date.getTime()) ? dateString : new Intl.DateTimeFormat("en", {
    day: "numeric", month: "short", year: "numeric",
  }).format(date);
}

function statusClass(status) {
  return String(status || "Pending").toLowerCase();
}

function badge(item) {
  return `<span class="type-pill ${item.item_type.toLowerCase()}">${escapeHtml(item.item_type)}</span>`;
}

function statusBadge(status) {
  return `<span class="status-pill ${statusClass(status)}">${escapeHtml(status)}</span>`;
}

function showToast(message, isError = false) {
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("visible");
  window.clearTimeout(showToast.timeout);
  showToast.timeout = window.setTimeout(() => toast.classList.remove("visible"), 3000);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Something went wrong. Please try again.");
  return result;
}

async function loadData() {
  pageContent.innerHTML = '<div class="loading">Getting your campus community up to date…</div>';
  try {
    [state.items, state.matches, state.reunited] = await Promise.all([
      api("/api/items"), api("/api/matches"), api("/api/stats").then((stats) => stats.reunited),
    ]);
    document.querySelector("#nav-count").textContent = state.items.length;
    document.querySelector("#match-count").textContent = state.matches.length;
    render();
  } catch (error) {
    pageContent.innerHTML = `<div class="panel empty-state"><div class="empty-illustration">!</div><strong>We could not load your items</strong><p>${escapeHtml(error.message)}</p><button class="secondary-button" data-action="refresh">Try again</button></div>`;
  }
}

function heading(eyebrow, title, subtitle, action = "") {
  return `<div class="page-heading"><div><div class="eyebrow"><span class="eyebrow-dot"></span>${eyebrow}</div><h1>${title}</h1><p class="page-subtitle">${subtitle}</p></div>${action}</div>`;
}

function emptyState(title, message, buttonLabel, page) {
  return `<div class="empty-state"><div class="empty-illustration">✧</div><strong>${title}</strong><p>${message}</p>${buttonLabel ? `<button class="soft-button" data-page="${page}" style="margin-top:13px">${buttonLabel}</button>` : ""}</div>`;
}

function activityRow(item) {
  return `<div class="activity-row">
    <div class="item-symbol">${iconFor(item.category)}</div>
    <div><div class="activity-title">${escapeHtml(item.item_name)}</div><div class="activity-meta">${escapeHtml(item.location)} · ${prettyDate(item.item_date)}</div></div>
    ${badge(item)}${statusBadge(item.status)}
  </div>`;
}

function miniMatch(match) {
  const lost = match.lost_item;
  const found = match.found_item;
  return `<div class="match-mini"><div class="match-avatars"><span>${iconFor(lost.category)}</span><span>${iconFor(found.category)}</span></div><div class="match-mini-copy"><strong>${escapeHtml(lost.item_name)} <span style="color:#a5a8b5">↔</span> ${escapeHtml(found.item_name)}</strong><small>${escapeHtml(lost.location)} · possible match</small></div><span class="match-score">${Math.round(match.score * 100)}%</span></div>`;
}

function renderDashboard() {
  const lost = state.items.filter((item) => item.item_type === "Lost");
  const found = state.items.filter((item) => item.item_type === "Found");
  const recent = state.items.slice(0, 5);
  return `${`<section class="welcome-banner">
    <div class="welcome-copy"><div class="eyebrow"><span class="eyebrow-dot"></span>YOUR CAMPUS COMMUNITY</div><h1>Lost something? Let's bring it home.</h1><p>A little kindness goes a long way. Report an item or see if your missing thing has turned up.</p></div>
    <div class="banner-actions"><button class="banner-button light" data-page="report-lost">＋ Report lost</button><button class="banner-button outline" data-page="report-found">I found something</button></div>
    <div class="banner-art" aria-hidden="true"><span></span><span></span></div>
  </section>
  <div class="stats-grid">
    <div class="stat-card"><span class="stat-icon purple">▤</span><div><span class="stat-label">All reports</span><strong class="stat-value">${state.items.length}</strong></div><span class="stat-note">campus-wide</span></div>
    <div class="stat-card"><span class="stat-icon blue">⌕</span><div><span class="stat-label">Lost items</span><strong class="stat-value">${lost.length}</strong></div><span class="stat-note">looking for home</span></div>
    <div class="stat-card"><span class="stat-icon green">✦</span><div><span class="stat-label">Found items</span><strong class="stat-value">${found.length}</strong></div><span class="stat-note">ready to return</span></div>
    <div class="stat-card"><span class="stat-icon amber">♡</span><div><span class="stat-label">Reunited</span><strong class="stat-value">${state.reunited}</strong></div><span class="stat-note">happy endings</span></div>
  </div>
  <div class="dashboard-grid">
    <section class="panel"><div class="panel-header"><div><h2 class="panel-title">Recent activity</h2><p class="panel-subtitle">The latest from your campus</p></div><button class="panel-link" data-page="browse">View all items →</button></div>
      <div class="activity-list">${recent.length ? recent.map(activityRow).join("") : emptyState("A fresh start", "No reports yet. Be the first to help someone find what they lost.", "Create a report", "report-lost")}</div>
    </section>
    <section class="panel"><div class="panel-header"><div><h2 class="panel-title">Possible matches <span class="nav-count violet">${state.matches.length}</span></h2><p class="panel-subtitle">A little detective work from Findly</p></div><button class="panel-link" data-page="matches">See all →</button></div>
      <div class="match-preview">${state.matches.length ? state.matches.slice(0, 3).map(miniMatch).join("") : emptyState("No matches just yet", "We'll compare reports as soon as something new comes in.", "", "")}</div>
    </section>
  </div>
  <div class="quick-strip">
    <button class="quick-card" data-page="report-lost"><span class="stat-icon purple">⌕</span><span><strong>Report a lost item</strong><small>Tell the community what you're missing</small></span><span class="quick-arrow">→</span></button>
    <button class="quick-card" data-page="report-found"><span class="stat-icon green">✦</span><span><strong>Report a found item</strong><small>Help someone get their item back</small></span><span class="quick-arrow">→</span></button>
    <button class="quick-card" data-page="browse"><span class="stat-icon blue">▤</span><span><strong>Browse all items</strong><small>See what's been reported on campus</small></span><span class="quick-arrow">→</span></button>
  </div>`}`;
}

function itemCard(item) {
  const recoverButton = item.status !== "Recovered"
    ? `<button class="soft-button" data-action="recover" data-id="${item.id}">Mark reunited</button>`
    : "";
  return `<article class="item-card">
    <div class="item-card-top"><div class="item-card-symbol">${iconFor(item.category)}</div><div style="display:flex;gap:6px;align-items:center">${badge(item)}${statusBadge(item.status)}</div></div>
    <h3>${escapeHtml(item.item_name)}</h3>
    <p class="item-card-description">${escapeHtml(item.description)}</p>
    <div class="item-detail"><span>⌖</span><span>${escapeHtml(item.location)}</span></div>
    <div class="item-detail"><span>▧</span><span>${escapeHtml(item.category)} · ${prettyDate(item.item_date)}</span></div>
    ${item.contact ? `<div class="item-detail"><span>♧</span><span>${escapeHtml(item.contact)}</span></div>` : ""}
    <div class="item-card-bottom"><small>Report #${item.id}</small><div class="card-actions">${recoverButton}<button class="danger-button" data-action="delete" data-id="${item.id}" aria-label="Delete ${escapeHtml(item.item_name)}">Delete</button></div></div>
  </article>`;
}

function renderBrowse() {
  const visible = state.items.filter((item) => {
    const matchesType = state.typeFilter === "All" || item.item_type === state.typeFilter;
    const matchesStatus = state.statusFilter === "All" || item.status === state.statusFilter;
    return matchesType && matchesStatus;
  });
  const options = (values, selected) => values.map((value) => `<option ${value === selected ? "selected" : ""}>${value}</option>`).join("");
  return `${heading("CAMPUS BOARD", "Browse items", "Search the community board and see if your item has been found.", '<button class="primary-button" data-page="report-lost"><span class="button-icon">＋</span> Add a report</button>')}
    <div class="filter-bar"><label class="filter-search"><span>⌕</span><input id="item-search" type="search" value="${escapeHtml(state.search)}" placeholder="Search name, place, category..."></label>
      <select class="select-control" id="type-filter" aria-label="Filter item type">${options(["All", "Lost", "Found"], state.typeFilter)}</select>
      <select class="select-control" id="status-filter" aria-label="Filter item status">${options(["All", "Pending", "Matched", "Recovered"], state.statusFilter)}</select>
      <span class="result-count">Showing <strong>${visible.length}</strong> ${visible.length === 1 ? "report" : "reports"}</span>
    </div>
    <div class="items-grid">${visible.length ? visible.map(itemCard).join("") : `<div class="panel" style="grid-column:1/-1">${emptyState("Nothing here yet", "Try a different search or filter, or add a new report.", "Add a report", "report-lost")}</div>`}</div>`;
}

function reportForm(type) {
  const isLost = type === "Lost";
  const typeLabel = isLost ? "lost" : "found";
  const selectOptions = categories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join("");
  return `${heading(isLost ? "LET'S FIND IT" : "YOU'RE A GOOD HUMAN", isLost ? "Report a lost item" : "Report a found item", isLost ? "Share a few details and let your campus community help." : "Help reunite an item with the person who misses it.", '<button class="secondary-button" data-page="browse">← Back to items</button>')}
    <div class="form-layout">
      <form class="form-card" id="report-form">
        <h2>Tell us about the ${typeLabel} item</h2>
        <p class="form-card-intro">${isLost ? "The more detail you share, the easier it is to recognize." : "A clear description helps us find the right owner."}</p>
        <div class="form-grid">
          <div class="field"><label for="item-name">Item name <small>Required</small></label><input id="item-name" name="item_name" maxlength="100" placeholder="e.g. Blue water bottle" required></div>
          <div class="field"><label for="item-category">Category <small>Required</small></label><select id="item-category" name="category" required><option value="" disabled selected>Select a category</option>${selectOptions}</select></div>
          <div class="field full"><label for="item-description">Description <small>Required</small></label><textarea id="item-description" name="description" maxlength="1000" placeholder="Color, brand, distinguishing details..." required></textarea></div>
          <div class="field"><label for="item-location">${isLost ? "Where did you last see it?" : "Where did you find it?"} <small>Required</small></label><input id="item-location" name="location" maxlength="150" placeholder="e.g. Library, second floor" required></div>
          <div class="field"><label for="item-date">${isLost ? "Date lost" : "Date found"} <small>Required</small></label><input id="item-date" name="item_date" type="date" max="${todayLocalDate()}" required></div>
          <div class="field full"><label for="item-contact">How can someone reach you? <small>Optional</small></label><input id="item-contact" name="contact" maxlength="120" placeholder="Email or phone number"></div>
        </div>
        <div class="form-footer"><p class="form-note">Your contact details are only shared with people viewing this report. Please don't include sensitive personal information.</p><button class="primary-button" type="submit"><span class="button-icon">＋</span> Submit ${typeLabel} report</button></div>
      </form>
      <aside class="form-aside"><div class="form-aside-icon">${isLost ? "⌕" : "✦"}</div><h3>${isLost ? "A few details make all the difference" : "Small kindness, big impact"}</h3><p>${isLost ? "Think about what makes this item unmistakably yours. A sticker, initials, color, or even what's inside can help." : "Found something valuable? Keep it somewhere safe and include the exact place where you picked it up."}</p>
        <ul class="tip-list"><li><span>✓</span><span>Be specific about the location</span></li><li><span>✓</span><span>Add colors and unique details</span></li><li><span>✓</span><span>Check back for possible matches</span></li></ul></aside>
    </div>`;
}

function todayLocalDate() {
  const today = new Date();
  const month = String(today.getMonth() + 1).padStart(2, "0");
  const day = String(today.getDate()).padStart(2, "0");
  return `${today.getFullYear()}-${month}-${day}`;
}

function matchCard(match, index) {
  const lost = match.lost_item;
  const found = match.found_item;
  const score = Math.round(match.score * 100);
  return `<article class="match-card">
    <div class="match-card-heading"><strong>Possible match <span style="color:#a2a6b5;font-weight:500">#${index + 1}</span></strong><div class="match-confidence"><div class="confidence-track"><div class="confidence-fill" style="width:${score}%"></div></div>${score}% similar</div></div>
    <div class="pair-grid">
      <div class="pair-item"><div class="pair-label">⌕ Lost item</div><strong>${escapeHtml(lost.item_name)}</strong><p>${escapeHtml(lost.category)} · ${escapeHtml(lost.location)}</p><p>${escapeHtml(lost.description)}</p></div>
      <div class="pair-item found-pair"><div class="pair-label">✦ Found item</div><strong>${escapeHtml(found.item_name)}</strong><p>${escapeHtml(found.category)} · ${escapeHtml(found.location)}</p><p>${escapeHtml(found.description)}</p></div>
    </div>
    <div class="match-card-footer"><small>Suggested from name, category, location &amp; description</small><button class="soft-button" data-action="mark-match" data-lost-id="${lost.id}" data-found-id="${found.id}">Mark as matched</button></div>
  </article>`;
}

function renderMatches() {
  return `${heading("A LITTLE SERENDIPITY", "Possible matches", "We compare item names, categories, descriptions, and locations to spot a connection.", '<button class="secondary-button" data-action="refresh">↻ Refresh</button>')}
    <div class="match-callout"><div class="match-callout-copy"><span class="match-callout-icon">✧</span><div><strong>${state.matches.length ? `${state.matches.length} possible ${state.matches.length === 1 ? "connection" : "connections"} found` : "We're keeping an eye out"}</strong><p>These are suggestions to help you connect—not confirmed matches.</p></div></div><span class="nav-count violet">${state.matches.length} suggestions</span></div>
    <div class="match-list">${state.matches.length ? state.matches.map(matchCard).join("") : `<div class="panel">${emptyState("No matches just yet", "When a lost report looks similar to something found, we'll show the connection here.", "Browse all items", "browse")}</div>`}</div>`;
}

function render() {
  const pageNames = { dashboard: "Overview", browse: "Browse items", "report-lost": "Report lost", "report-found": "Report found", matches: "Possible matches" };
  breadcrumbCurrent.textContent = pageNames[state.page] || "Overview";
  document.querySelectorAll(".nav-link").forEach((link) => link.classList.toggle("active", link.dataset.page === state.page));
  const views = {
    dashboard: renderDashboard,
    browse: renderBrowse,
    "report-lost": () => reportForm("Lost"),
    "report-found": () => reportForm("Found"),
    matches: renderMatches,
  };
  pageContent.innerHTML = (views[state.page] || renderDashboard)();
  document.querySelector("#sidebar").classList.remove("open");
}

async function refreshAndRender() {
  try {
    [state.items, state.matches, state.reunited] = await Promise.all([
      api("/api/items"), api("/api/matches"), api("/api/stats").then((stats) => stats.reunited),
    ]);
    document.querySelector("#nav-count").textContent = state.items.length;
    document.querySelector("#match-count").textContent = state.matches.length;
    render();
  } catch (error) {
    showToast(error.message, true);
  }
}

document.addEventListener("click", async (event) => {
  const pageLink = event.target.closest("[data-page]");
  if (pageLink) {
    event.preventDefault();
    state.page = pageLink.dataset.page;
    render();
    return;
  }
  const action = event.target.closest("[data-action]");
  if (!action) return;
  const itemId = Number(action.dataset.id);
  try {
    if (action.dataset.action === "refresh") {
      await refreshAndRender();
    } else if (action.dataset.action === "recover") {
      await api(`/api/items/${itemId}`, { method: "PATCH", body: JSON.stringify({ status: "Recovered" }) });
      showToast("Item marked as reunited. What a lovely ending!");
      await refreshAndRender();
    } else if (action.dataset.action === "delete") {
      if (!window.confirm("Delete this item report? This cannot be undone.")) return;
      await api(`/api/items/${itemId}`, { method: "DELETE" });
      showToast("Report deleted.");
      await refreshAndRender();
    } else if (action.dataset.action === "mark-match") {
      await api("/api/matches", {
        method: "POST",
        body: JSON.stringify({
          lost_item_id: Number(action.dataset.lostId),
          found_item_id: Number(action.dataset.foundId),
        }),
      });
      showToast("Both reports are now marked as matched.");
      await refreshAndRender();
    }
  } catch (error) {
    showToast(error.message, true);
  }
});

document.addEventListener("input", (event) => {
  if (event.target.id === "item-search") {
    state.search = event.target.value;
    const term = state.search.trim().toLocaleLowerCase();
    const filtered = state.items.filter((item) => {
      const typeOk = state.typeFilter === "All" || item.item_type === state.typeFilter;
      const statusOk = state.statusFilter === "All" || item.status === state.statusFilter;
      const textOk = [item.item_name, item.category, item.description, item.location, item.item_date, item.item_type, item.status]
        .some((value) => String(value).toLocaleLowerCase().includes(term));
      return typeOk && statusOk && textOk;
    });
    const grid = document.querySelector(".items-grid");
    const count = document.querySelector(".result-count");
    if (grid) grid.innerHTML = filtered.length ? filtered.map(itemCard).join("") : `<div class="panel" style="grid-column:1/-1">${emptyState("No reports match", "Try a different search term or clear your filters.", "", "")}</div>`;
    if (count) count.innerHTML = `Showing <strong>${filtered.length}</strong> ${filtered.length === 1 ? "report" : "reports"}`;
  }
  if (event.target.id === "global-search") {
    state.search = event.target.value;
    state.page = "browse";
    state.typeFilter = "All";
    state.statusFilter = "All";
    render();
    const search = document.querySelector("#item-search");
    if (search) {
      search.value = state.search;
      search.focus();
      search.dispatchEvent(new Event("input", { bubbles: true }));
    }
  }
});

document.addEventListener("change", (event) => {
  if (event.target.id === "type-filter") {
    state.typeFilter = event.target.value;
    render();
  }
  if (event.target.id === "status-filter") {
    state.statusFilter = event.target.value;
    render();
  }
});

document.addEventListener("submit", async (event) => {
  if (event.target.id !== "report-form") return;
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target).entries());
  data.item_type = state.page === "report-lost" ? "Lost" : "Found";
  try {
    const item = await api("/api/items", { method: "POST", body: JSON.stringify(data) });
    showToast(`Report submitted! Your item reference is #${item.id}.`);
    state.page = "browse";
    state.search = "";
    await refreshAndRender();
  } catch (error) {
    showToast(error.message, true);
  }
});

document.querySelector("#mobile-menu").addEventListener("click", () => {
  document.querySelector("#sidebar").classList.toggle("open");
});

document.addEventListener("keydown", (event) => {
  if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
    event.preventDefault();
    globalSearch.focus();
  }
  if (event.key === "Escape") {
    document.querySelector("#sidebar").classList.remove("open");
    globalSearch.blur();
  }
});

loadData();
