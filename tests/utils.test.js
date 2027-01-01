// Run from the project folder with: node --test tests/utils.test.js
process.env.TZ = "America/New_York";  // the date must be right wherever the device is
const test = require("node:test");
const assert = require("node:assert");
const { escapeHtml, csvText, cardLines, todayInIndia, isFutureDate, refreshLogin } = require("../frontend/utils.js");

test("HTML in a description is shown as text", () => {
  assert.strictEqual(escapeHtml(`<img src=x onerror="a('&')">`),
    "&lt;img src=x onerror=&quot;a(&#39;&amp;&#39;)&quot;&gt;");
});

test("CSV keeps commas and quotes, and disarms formulas", () => {
  assert.strictEqual(csvText('6" pizza, large'), '"6"" pizza, large"');
  assert.strictEqual(csvText("=1+1"), `"'=1+1"`);
});

test("a chat card shows exactly what will change", () => {
  const before = { category: "Food", amount: "250.00", description: "Lunch", date: "2026-12-31" };
  assert.deepStrictEqual(cardLines({ action: "add", before: null, after: before }),
    ["Lunch", "Rs.250", "Food", "2026-12-31"]);
  assert.deepStrictEqual(cardLines({ action: "delete", before, after: null }),
    ["Lunch", "Rs.250", "Food", "2026-12-31"]);
  assert.deepStrictEqual(cardLines({ action: "edit", before, after: { ...before, amount: "300.50" } }),
    ["Lunch", "Rs.250 → Rs.300.5", "Food", "2026-12-31"]);
});

test("today changes at midnight in India", () => {
  assert.strictEqual(todayInIndia(new Date("2026-12-31T18:29:59Z")), "2026-12-31"); // 11:59:59 PM
  assert.strictEqual(todayInIndia(new Date("2026-12-31T18:30:00Z")), "2027-01-01"); // midnight
  assert.strictEqual(todayInIndia(new Date("2026-12-31T20:30:00Z")), "2027-01-01"); // 2:00 AM
});

test("only dates after today in India are future dates", () => {
  const now = new Date("2026-12-31T18:31:00Z"); // 12:01 AM on 1 January in India
  assert.strictEqual(isFutureDate("2026-12-31", now), false);
  assert.strictEqual(isFutureDate("2027-01-01", now), false);
  assert.strictEqual(isFutureDate("2027-01-02", now), true);
  assert.strictEqual(isFutureDate("2027-05-08", now), true);
});

// A pretend browser: stored tokens, plus a server that gives each reply in turn
function fakeBrowser(...replies) {
  const store = { token: "old", refreshToken: "r1" };
  global.localStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; } };
  const calls = [];
  global.fetch = async (url, options) => {
    calls.push(JSON.parse(options.body));
    const reply = replies.shift();
    if (reply instanceof Error) throw reply;
    return { status: reply.status, ok: reply.status === 200, json: async () => reply.body };
  };
  return { store, calls };
}

test("an expired login is refreshed once, even by several requests together", async () => {
  const { store, calls } = fakeBrowser({ status: 200, body: { access_token: "new", refresh_token: "r2" } });
  assert.deepStrictEqual(await Promise.all([refreshLogin("old"), refreshLogin("old")]), [true, true]);
  assert.deepStrictEqual(calls, [{ refresh_token: "r1" }]);
  assert.deepStrictEqual(store, { token: "new", refreshToken: "r2" });
});

test("only a refused refresh token means logging in again", async () => {
  fakeBrowser({ status: 401 });
  assert.strictEqual(await refreshLogin("old"), false);
  const { store } = fakeBrowser({ status: 503 }, new TypeError("offline"));
  await assert.rejects(refreshLogin("old"));
  await assert.rejects(refreshLogin("old"));
  assert.deepStrictEqual(store, { token: "old", refreshToken: "r1" });
});
