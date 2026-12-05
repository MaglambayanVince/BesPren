// Tests for the pure logic in static/js/motion.js.  Run:  node tests/test_motion.js
const M = require("../static/js/motion.js");
const assert = require("assert");
assert.deepStrictEqual([...M.track("a", [1, 2])], []);               // first look: nothing counts as new
assert.deepStrictEqual([...M.track("a", [1, 2, 3])], [3]);            // an added item is new
assert.deepStrictEqual([...M.track("a", [1, 3])], []);                // a removed item is not
assert.deepStrictEqual([...M.track("b", [9])], []);                   // lists are tracked separately
assert.strictEqual(M.mode(), "full");
const el = { textContent: "", isConnected: true };
M.count(el, 1234.5, { key: "k", format: (n) => "P" + n.toFixed(2) });
assert.strictEqual(el.textContent, "P1234.50");                       // the final text is always the true value
const fill = { style: {}, classList: { add() {} } };
M.bar(fill, 40, "bar");
assert.strictEqual(fill.style.width, "40%");
M.bar(fill, 250, "bar");
assert.strictEqual(fill.style.width, "100%");                         // bars never draw past full
console.log("motion tests passed");
