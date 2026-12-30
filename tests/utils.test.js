// Run from the project folder with: node --test tests/utils.test.js
process.env.TZ = "Asia/Kolkata";
const test = require("node:test");
const assert = require("node:assert");
const { escapeHtml, csvText, localDateString, refreshLogin } = require("../frontend/utils.js");

test("HTML in a description is shown as text", () => {
  assert.strictEqual(escapeHtml(`<img src=x onerror="a('&')">`),
    "&lt;img src=x onerror=&quot;a(&#39;&amp;&#39;)&quot;&gt;");
});

test("CSV keeps commas and quotes, and disarms formulas", () => {
  assert.strictEqual(csvText('6" pizza, large'), '"6"" pizza, large"');
  assert.strictEqual(csvText("=1+1"), `"'=1+1"`);
});

test("date is correct in India just after midnight", () => {
  const twoAM = new Date("2026-07-23T20:30:00Z"); // 2:00 AM on 24 July in India
  assert.strictEqual(localDateString(twoAM), "2026-07-24");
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
