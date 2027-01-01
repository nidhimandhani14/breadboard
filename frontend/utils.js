// Small helpers shared by index.html and auth.html.

// The backend address: empty means "wherever this page was loaded from".
// VS Code Live Server (port 5500) serves only the pages, so there it is spelled out.
const API = typeof location !== "undefined" && location.port === "5500" ? "http://127.0.0.1:8000" : "";

// Makes text safe to place inside HTML, so "<b>" is shown instead of being run
function escapeHtml(value) {
  const replacements = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, (ch) => replacements[ch]);
}

// Wraps text for a CSV file. A quote inside the text must be doubled.
// A leading = + - @ gets a ' in front, so Excel shows it instead of running it as a formula.
function csvText(value) {
  let text = String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = "'" + text;
  return `"${text.replace(/"/g, '""')}"`;
}

// Today in India as YYYY-MM-DD, whatever timezone the device is set to. The server uses the same rule.
// toISOString() gives the UTC date, so move the time ahead by 5:30 first.
function todayInIndia(now = new Date()) {
  return new Date(now.getTime() + 5.5 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

// Dates written as YYYY-MM-DD sort like text
function isFutureDate(date, now = new Date()) {
  return date > todayInIndia(now);
}

// What a chat card will do, as short lines. An edit shows each changed field as "old → new".
function cardLines({ action, before, after }) {
  const show = (field, value) => field === "amount" ? `Rs.${Number(value).toLocaleString("en-IN")}` : value;
  return ["description", "amount", "category", "date"].map((field) => {
    if (action !== "edit") return show(field, (after || before)[field]);
    return before[field] === after[field]
      ? show(field, after[field])
      : `${show(field, before[field])} → ${show(field, after[field])}`;
  });
}

// Reads the error text sent by the backend, or falls back to a general message
async function errorDetail(response, fallback) {
  try {
    const data = await response.json();
    return typeof data.detail === "string" ? data.detail : fallback;
  } catch {
    return fallback;
  }
}

// Gets new tokens after the access token expired. Returns true if there is a new one to use,
// and false if the user must log in again. Throws if the server can't be reached or is
// waking up, so a bad connection never logs anyone out.
async function refreshLogin(expiredToken) {
  const refresh = async () => {
    // Another tab or request may have refreshed while this one waited
    if (localStorage.getItem("token") !== expiredToken) return true;

    const response = await fetch(`${API}/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: localStorage.getItem("refreshToken") || "" }),
    });
    if (response.status === 401) return false;
    if (!response.ok) throw new Error("Could not refresh the login");

    const data = await response.json();
    localStorage.setItem("token", data.access_token);
    localStorage.setItem("refreshToken", data.refresh_token);
    return true;
  };
  // One refresh at a time, across all open tabs
  return navigator.locks ? navigator.locks.request("breadboard-refresh", refresh) : refresh();
}

// Lets Node load this file in tests. Browsers skip it.
if (typeof module !== "undefined") {
  module.exports = { escapeHtml, csvText, cardLines, todayInIndia, isFutureDate, refreshLogin };
}
