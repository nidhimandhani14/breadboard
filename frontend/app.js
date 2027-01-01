const categoryColors = {
  Food:          { bg: "rgba(236, 72, 153, 0.15)", color: "#ec4899" }, 
  Transport:     { bg: "rgba(6, 182, 212, 0.15)",  color: "#06b6d4" }, 
  Shopping:      { bg: "rgba(139, 92, 246, 0.15)", color: "#8b5cf6" }, 
  Entertainment: { bg: "rgba(245, 158, 11, 0.15)", color: "#f59e0b" }, 
  Electronics:   { bg: "rgba(16, 185, 129, 0.15)", color: "#10b981" }, 
  Health:        { bg: "rgba(244, 63, 94, 0.15)",  color: "#f43f5e" }, 
  Education:     { bg: "rgba(59, 130, 246, 0.15)", color: "#3b82f6" }, 
  Other:         { bg: "rgba(161, 161, 170, 0.15)", color: "#a1a1aa" }, 
};

let pieChartInstance = null;
let barChartInstance = null;
let currentExpenses = []; 

let sortCol = "";
let sortAsc = true;
let isDropdownPopulated = false; 

// ─────────────────────────────────────────
// AUTH HELPER
// ─────────────────────────────────────────
function authHeaders() {
  return {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${localStorage.getItem("token")}`
  };
}

// Every request to the backend goes through here.
// Returns null if the server can't be reached or the login has expired;
// the user has already been told, so callers just stop.
async function apiFetch(path, options = {}) {
  const send = () => fetch(`${API}${path}`, { ...options, headers: authHeaders() });
  try {
    const token  = localStorage.getItem("token");
    let response = await send();
    if (response.status === 401 && await refreshLogin(token)) {
      response = await send();  // try once more with the new token
    }
    if (response.status === 401) {
      logout();
      return null;
    }
    return response;
  } catch {
    showToast("Could not reach the server. Please try again.", true);
    return null;
  }
}

// ─────────────────────────────────────────
// INITIALIZATION
// ─────────────────────────────────────────
window.onload = () => {
  const token = localStorage.getItem("token");
  if (!token) {
    window.location.href = "auth.html";
    return;
  }

  const name = localStorage.getItem("userName");
  if (name) {
    const firstName = name.split(' ')[0];
    document.getElementById("userName").textContent = `Welcome, ${firstName}`;
  }

  initTheme();
  setDefaultDate();
  loadExpenses();
  showExtraCards();
};

function setDefaultDate() {
  document.getElementById("date").value = todayInIndia();
  limitDatePickers();
}

// The date pickers stop at today
function limitDatePickers() {
  document.getElementById("date").max = document.getElementById("editDate").max = todayInIndia();
}

// "Today" moves on if the page stays open overnight
document.addEventListener("visibilitychange", limitDatePickers);

// ─────────────────────────────────────────
// DYNAMIC MONTH DROPDOWN (Grouped by Year)
// ─────────────────────────────────────────
function populateMonthDropdown(expenses) {
  const select = document.getElementById("monthFilter");
  if (!select) return;

  select.innerHTML = '<option value="">All Months</option>';

  const today = new Date();
  let oldestDate = new Date();

  if (expenses && expenses.length > 0) {
    const oldestDateString = expenses.reduce((min, exp) => exp.date < min ? exp.date : min, expenses[0].date);
    oldestDate = new Date(oldestDateString);
  } else {
    oldestDate.setFullYear(today.getFullYear() - 1);
  }

  const monthsDiff = (today.getFullYear() - oldestDate.getFullYear()) * 12 + (today.getMonth() - oldestDate.getMonth());
  const totalMonthsToShow = Math.max(12, monthsDiff + 1); 

  let currentOptGroup = null;
  let currentYear = -1;

  for (let i = 0; i < totalMonthsToShow; i++) {
    const d = new Date(today.getFullYear(), today.getMonth() - i, 1);
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const value = `${year}-${month}`;
    const label = d.toLocaleString('default', { month: 'long' }); 

    if (year !== currentYear) {
      currentOptGroup = document.createElement("optgroup");
      currentOptGroup.label = `── ${year} ──`;
      select.appendChild(currentOptGroup);
      currentYear = year;
    }
    
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    currentOptGroup.appendChild(option);
  }
}

// ─────────────────────────────────────────
// THEME TOGGLE
// ─────────────────────────────────────────
function initTheme() {
  const savedTheme = localStorage.getItem("theme");
  if (savedTheme === "light") {
    document.body.classList.add("light-mode");
    document.getElementById("themeToggle").textContent = "🌙";
  }
}

function toggleTheme() {
  const isLight = document.body.classList.toggle("light-mode");
  const toggleBtn = document.getElementById("themeToggle");
  
  if (isLight) {
    localStorage.setItem("theme", "light");
    toggleBtn.textContent = "🌙";
  } else {
    localStorage.setItem("theme", "dark");
    toggleBtn.textContent = "☀️";
  }
}

// ─────────────────────────────────────────
// LOGOUT
// ─────────────────────────────────────────
function logout() {
  const refreshToken = localStorage.getItem("refreshToken");
  if (refreshToken) {
    // Cancels the login on the server. keepalive lets it finish after leaving this page.
    fetch(`${API}/logout`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
      keepalive: true,
    }).catch(() => {});
  }
  localStorage.removeItem("refreshToken");
  localStorage.removeItem("token");
  localStorage.removeItem("userName");
  window.location.href = "auth.html";
}

// ─────────────────────────────────────────
// TOAST NOTIFICATION
// ─────────────────────────────────────────
function showToast(msg, isError = false) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.className = "toast" + (isError ? " error" : "") + " show";
  setTimeout(() => (toast.className = "toast"), 3000);
}

// ─────────────────────────────────────────
// CARDS THAT NOT EVERYONE SEES
// ─────────────────────────────────────────
async function showExtraCards() {
  const response = await apiFetch("/me");
  if (!response || !response.ok) return;
  const me = await response.json();
  if (me.is_owner) document.getElementById("inviteCard").style.display = "block";
  if (me.ai_available) document.getElementById("chatCard").style.display = "block";
}

// ─────────────────────────────────────────
// AI CHAT
// Everything is added as plain text, never as HTML.
// ─────────────────────────────────────────
let chatHistory = [];  // only in this page, so it is gone when the page closes

function remember(who, text) {
  const line = { who, text: text.slice(0, 1000) };
  chatHistory = [...chatHistory, line].slice(-10);  // the most the server accepts
  return line;
}

function addChatElement(tag, className, text, parent = document.getElementById("chatLog")) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  parent.appendChild(element);
  const log = document.getElementById("chatLog");
  log.scrollTop = log.scrollHeight;
  return element;
}

async function sendChat(event) {
  event.preventDefault();
  const input   = document.getElementById("chatInput");
  const button  = document.getElementById("chatSend");
  const message = input.value.trim();
  if (!message || button.disabled) return;

  button.disabled = true;  // one message at a time
  input.value = "";
  addChatElement("p", "chat-line user", message);
  const waiting = addChatElement("p", "chat-line ai", "Thinking...");
  try {
    const response = await apiFetch("/chat", {
      method: "POST",
      body: JSON.stringify({ message, history: chatHistory }),
    });
    if (!response || !response.ok) {
      waiting.textContent = response ? await errorDetail(response, "Something went wrong!") : "Could not reach the server.";
      input.value = input.value || message;  // so it can be sent again
      return;
    }
    const { text, facts, cards } = await response.json();
    waiting.textContent = text;
    // Straight from the backend, so a wrong date range is easy to notice
    facts.filter((fact) => !text.includes(fact)).forEach((fact) => addChatElement("p", "chat-fact", fact));
    remember("user", message);
    remember("ai", text);
    cards.forEach(showChatCard);
  } finally {
    button.disabled = false;
    input.focus();
  }
}

function showChatCard(card) {
  const title   = { add: "Add expense", edit: "Change expense", delete: "Delete expense" }[card.action];
  const lines   = cardLines(card);
  const box     = addChatElement("div", "chat-card", "");
  addChatElement("strong", "", title, box);
  lines.forEach((line) => addChatElement("span", "", line, box));
  const buttons = addChatElement("div", "chat-buttons", "", box);
  const line    = remember("ai", `Card: ${title}: ${lines.join(", ")} (waiting for Confirm)`);

  const choose = async (path) => {
    [...buttons.children].forEach((b) => (b.disabled = true));  // a double tap does nothing
    const response = await apiFetch(`/proposals/${card.id}/${path}`, { method: "POST" });
    if (!response) {  // no connection, so let the user try again
      [...buttons.children].forEach((b) => (b.disabled = false));
      return;
    }
    const result = response.ok ? (await response.json()).message : await errorDetail(response, "Something went wrong!");
    buttons.textContent = result;
    line.text = line.text.replace("waiting for Confirm", result);
    if (response.ok && path === "confirm") {
      isDropdownPopulated = false;
      loadExpenses();
    }
  };
  addChatElement("button", "btn-secondary chat-confirm", "Confirm", buttons).onclick = () => choose("confirm");
  addChatElement("button", "btn-secondary", "Cancel", buttons).onclick = () => choose("cancel");
}

// ─────────────────────────────────────────
// INVITE A FRIEND (owner only)
// ─────────────────────────────────────────

async function createInvite() {
  const button = document.getElementById("inviteButton");
  button.disabled = true;  // a double tap would make two codes
  try {
    const response = await apiFetch("/invites", { method: "POST" });
    if (!response) return;
    if (!response.ok) {
      showToast(await errorDetail(response, "Could not create a code."), true);
      return;
    }
    const { code, days } = await response.json();
    document.getElementById("inviteCode").value = code;
    document.getElementById("inviteNote").textContent =
      `Works once, for ${days} days. Copy it now, because it can't be shown again.`;
    document.getElementById("inviteResult").style.display = "block";
  } finally {
    button.disabled = false;
  }
}

async function copyInvite() {
  const input = document.getElementById("inviteCode");
  try {
    await navigator.clipboard.writeText(input.value);
    showToast("Invite code copied.");
  } catch {
    input.select();
    showToast("Could not copy. The code is selected, so copy it yourself.", true);
  }
}

// ─────────────────────────────────────────
// ADD EXPENSE
// ─────────────────────────────────────────
async function addExpense() {
  const category    = document.getElementById("category").value;
  const amount      = parseFloat(document.getElementById("amount").value);
  const description = document.getElementById("description").value.trim();
  const date        = document.getElementById("date").value;

  if (!category || !amount || !description || !date) {
    showToast("Please fill all fields!", true);
    return;
  }

  if (amount <= 0) {
    showToast("Amount must be more than zero.", true);
    return;
  }

  if (isFutureDate(date)) {
    showToast("The date can't be in the future.", true);
    return;
  }

  const response = await apiFetch("/add-expense", {
    method: "POST",
    body: JSON.stringify({ category, amount, description, date }),
  });
  if (!response) return;

  if (response.ok) {
    document.getElementById("amount").value = "";
    document.getElementById("description").value = "";
    showToast("Expense added successfully.");
    isDropdownPopulated = false; 
    loadExpenses();
  } else {
    showToast(await errorDetail(response, "Something went wrong!"), true);
  }
}

// ─────────────────────────────────────────
// LOAD ALL EXPENSES
// ─────────────────────────────────────────
async function loadExpenses() {
  const monthPicker = document.getElementById("monthFilter");
  const monthValue = monthPicker ? monthPicker.value : "";
  
  const response = await apiFetch(monthValue ? `/expenses?month=${monthValue}` : "/expenses");
  if (!response) return;
  if (!response.ok) {
    showToast("Could not load expenses.", true);
    return;
  }

  const expenses = await response.json();
  currentExpenses = expenses; 

  if (!isDropdownPopulated && monthValue === "") {
    populateMonthDropdown(expenses);
    isDropdownPopulated = true;
  }

  updateSummary(expenses);
  renderPieChart(expenses);
  renderBarChart(expenses);
  loadAnomalies(expenses);
  
  applySearchAndSort(); 
}

// ─────────────────────────────────────────
// SEARCH & SORT TABLE
// ─────────────────────────────────────────
function sortTable(column) {
  if (sortCol === column) {
    sortAsc = !sortAsc; 
  } else {
    sortCol = column;
    sortAsc = true;     
  }
  applySearchAndSort();
}

function applySearchAndSort() {
  let filtered = [...currentExpenses];
  
  const query = document.getElementById("searchInput").value.toLowerCase();
  if (query) {
    filtered = filtered.filter(e => 
      e.description.toLowerCase().includes(query) || 
      e.category.toLowerCase().includes(query) ||
      e.amount.toString().includes(query)
    );
  }

  if (sortCol) {
    filtered.sort((a, b) => {
      let valA = a[sortCol];
      let valB = b[sortCol];
      
      if (typeof valA === 'string') valA = valA.toLowerCase();
      if (typeof valB === 'string') valB = valB.toLowerCase();

      if (valA < valB) return sortAsc ? -1 : 1;
      if (valA > valB) return sortAsc ? 1 : -1;
      return 0;
    });
  }

  renderTable(filtered);
}

function renderTable(expensesToRender) {
  const tbody = document.getElementById("expenseTableBody");

  if (expensesToRender.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-state">No expenses match your search.</td></tr>`;
    return;
  }

  tbody.innerHTML = expensesToRender.map((exp) => {
    const c = categoryColors[exp.category] || categoryColors["Other"];
    return `
      <tr>
        <td>${exp.id}</td>
        <td>
          <span class="category-badge" style="background:${c.bg};color:${c.color}">
            ${escapeHtml(exp.category)}
          </span>
        </td>
        <td>${escapeHtml(exp.description)}</td>
        <td><strong>Rs.${exp.amount.toLocaleString()}</strong></td>
        <td>${escapeHtml(exp.date)}</td>
        <td>
          <button class="btn-logout" onclick="openEditModal(${exp.id})" style="padding: 4px 8px; font-size: 12px; margin-right: 4px;">Edit</button>
          <button class="btn-delete" onclick="deleteExpense(${exp.id})">Delete</button>
        </td>
      </tr>`;
  }).join("");
}

// ─────────────────────────────────────────
// EDIT EXPENSE
// ─────────────────────────────────────────
function openEditModal(id) {
  const exp = currentExpenses.find((e) => e.id === id);
  if (!exp) return;

  document.getElementById("editId").value = exp.id;
  document.getElementById("editCategory").value = exp.category;
  document.getElementById("editAmount").value = exp.amount;
  document.getElementById("editDescription").value = exp.description;
  document.getElementById("editDate").value = exp.date;
  limitDatePickers();

  document.getElementById("editModal").style.display = "flex";
}

function closeEditModal() {
  document.getElementById("editModal").style.display = "none";
}

async function saveEditExpense() {
  const id          = document.getElementById("editId").value;
  const category    = document.getElementById("editCategory").value;
  const amount      = parseFloat(document.getElementById("editAmount").value);
  const description = document.getElementById("editDescription").value.trim();
  const date        = document.getElementById("editDate").value;

  if (!category || !amount || !description || !date) {
    showToast("Please fill all fields!", true);
    return;
  }

  if (amount <= 0) {
    showToast("Amount must be more than zero.", true);
    return;
  }

  if (isFutureDate(date)) {
    showToast("The date can't be in the future.", true);
    return;
  }

  const response = await apiFetch(`/expense/${id}`, {
    method: "PUT",
    body: JSON.stringify({ category, amount, description, date }),
  });
  if (!response) return;

  if (response.ok) {
    closeEditModal();
    showToast("Expense updated.");
    isDropdownPopulated = false;
    document.getElementById("monthFilter").value = ""; 
    loadExpenses();
  } else {
    showToast(await errorDetail(response, "Could not update expense."), true);
  }
}

// ─────────────────────────────────────────
// SUMMARY CARDS
// ─────────────────────────────────────────
function updateSummary(expenses) {
  // Say which period the total covers
  const monthPicker = document.getElementById("monthFilter");
  const monthName   = monthPicker.selectedOptions[0]?.textContent;
  document.getElementById("totalLabel").textContent = monthPicker.value
    ? `Total for ${monthName} ${monthPicker.value.slice(0, 4)}`
    : "All-Time Total";

  const total = expenses.reduce((sum, e) => sum + e.amount, 0);
  document.getElementById("totalAmount").textContent = `Rs.${total.toLocaleString()}`;
  document.getElementById("totalCount").textContent  = expenses.length;

  if (expenses.length === 0) {
    document.getElementById("topCategory").textContent = "--";
    return;
  }

  const catTotals = {};
  expenses.forEach((e) => {
    catTotals[e.category] = (catTotals[e.category] || 0) + e.amount;
  });

  const top = Object.entries(catTotals).sort((a, b) => b[1] - a[1])[0];
  document.getElementById("topCategory").textContent = top[0];
}

// ─────────────────────────────────────────
// PIE CHART
// ─────────────────────────────────────────
function renderPieChart(expenses) {
  const catTotals = {};
  expenses.forEach((e) => {
    catTotals[e.category] = (catTotals[e.category] || 0) + e.amount;
  });

  const labels = Object.keys(catTotals);
  const data   = Object.values(catTotals);

  if (pieChartInstance) pieChartInstance.destroy();

  const ctx = document.getElementById("pieChart").getContext("2d");
  pieChartInstance = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data,
        // Same colours as the category badges in the table
        backgroundColor: labels.map((l) => (categoryColors[l] || categoryColors["Other"]).color),
        borderWidth: 0,
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          position: "bottom",
          labels: { color: "#a1a1aa", padding: 16, font: { size: 12 } }
        }
      }
    }
  });
}

// ─────────────────────────────────────────
// BAR CHART
// ─────────────────────────────────────────
function renderBarChart(expenses) {
  const dateTotals = {};
  expenses.forEach((e) => {
    dateTotals[e.date] = (dateTotals[e.date] || 0) + e.amount;
  });

  const sortedDates = Object.keys(dateTotals).sort();
  const data        = sortedDates.map((d) => dateTotals[d]);

  if (barChartInstance) barChartInstance.destroy();

  const ctx = document.getElementById("barChart").getContext("2d");
  barChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: sortedDates,
      datasets: [{
        label: "Daily Spending (Rs.)",
        data,
        backgroundColor: "#8b5cf6",
        borderRadius: 8,
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: { ticks: { color: "#a1a1aa" }, grid: { color: "#27272a" } },
        y: { ticks: { color: "#a1a1aa" }, grid: { color: "#27272a" } }
      }
    }
  });
}

// ─────────────────────────────────────────
// ANOMALY ALERTS
// ─────────────────────────────────────────
async function loadAnomalies(expenses) {
  const response = await apiFetch("/anomalies");
  if (!response || !response.ok) return;

  const data       = await response.json();
  const flaggedIds = data.anomaly_ids;

  const section = document.getElementById("anomalySection");
  const list    = document.getElementById("anomalyList");

  // Alerts cover all months, so keep only the ones in the month being viewed
  const flaggedExpenses = expenses.filter(e => flaggedIds.includes(e.id));
  if (flaggedExpenses.length === 0) {
    section.style.display = "none";
    return;
  }

  section.style.display = "block";

  list.innerHTML = flaggedExpenses.map(exp => `
    <div class="anomaly-item">
      <div class="anomaly-left">
        <span class="anomaly-label">Sus Spending Detected</span>
        <span class="anomaly-desc">${escapeHtml(exp.description)} — ${escapeHtml(exp.category)}</span>
      </div>
      <div class="anomaly-right">
        <span class="anomaly-amount">Rs.${exp.amount.toLocaleString()}</span>
        <span class="anomaly-date">${escapeHtml(exp.date)}</span>
      </div>
    </div>
  `).join("");
}

// ─────────────────────────────────────────
// DELETE EXPENSE
// ─────────────────────────────────────────
async function deleteExpense(id) {
  const exp = currentExpenses.find((e) => e.id === id);
  if (!exp) return;
  if (!confirm(`Delete "${exp.description}" (Rs.${exp.amount.toLocaleString()})? This can't be undone.`)) return;

  const response = await apiFetch(`/expense/${id}`, { method: "DELETE" });
  if (!response) return;

  if (response.ok) {
    showToast("Expense deleted.");
    loadExpenses();
  } else {
    showToast("Could not delete.", true);
  }
}

// ─────────────────────────────────────────
// EXPORT TO CSV
// ─────────────────────────────────────────
function exportToCSV() {
  if (!currentExpenses || currentExpenses.length === 0) {
    showToast("No data to export!", true);
    return;
  }

  const headers = ["ID", "Category", "Description", "Amount", "Date"];
  const rows = currentExpenses.map(exp => {
    return [
      exp.id, 
      csvText(exp.category),
      csvText(exp.description),
      exp.amount, 
      exp.date
    ].join(",");
  });

  const csvContent = [headers.join(","), ...rows].join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  
  const link = document.createElement("a");
  link.setAttribute("href", url);
  link.setAttribute("download", "breadboard_export.csv");
  link.style.visibility = "hidden";
  
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}
