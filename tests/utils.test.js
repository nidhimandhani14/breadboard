// Run from the project folder with: node --test tests/utils.test.js
process.env.TZ = "Asia/Kolkata";
const test = require("node:test");
const assert = require("node:assert");
const { escapeHtml, csvText, localDateString } = require("../frontend/utils.js");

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
