const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("client/app.js", "utf8");
function slice(startMarker, endMarker) {
  const start = source.indexOf(startMarker);
  const end = source.indexOf(endMarker, start);
  assert(start >= 0 && end > start, `missing ${startMarker}`);
  return source.slice(start, end);
}
const context = {
  state: { statusDefs: { poison: { id: "poison", kind: "dot", tags: ["poison", "debuff"] }, haste: { id: "haste", kind: "modifier", tags: ["buff"] } } },
};
vm.createContext(context);
vm.runInContext([
  slice("const PLACEHOLDER_MARK", "function combatChargeMarkup("),
  slice("function statusCategory(", "function renderCombatActions("),
  slice("function limitTags(", "function renderAbilityTags("),
].join("\n") + "\nthis.api = {displayText, chargeTurnsLeft, chargeTimingText, statusCategory, limitTags};", context);
const api = context.api;

// Engine-recorded charge steps arrive on stdin from tests/test_combat_ui_057.py.
const steps = JSON.parse(fs.readFileSync(0, "utf8") || "[]");
for (const step of steps) {
  const turns = step.released_round - step.round + 1;
  const expected = turns <= 1 ? "次の敵の行動で発動" : `発動まであと${turns}ターン`;
  assert.equal(api.chargeTimingText({ release_round: step.release_round }, step.round), expected, JSON.stringify(step));
}

const mark = String.fromCharCode(0x3010, 0x4EEE, 0x3011);
assert.equal(api.displayText(`${mark}敵が力を溜めた`), "敵が力を溜めた");
assert.equal(api.displayText(null), "");

assert.equal(api.statusCategory({ tags: ["buff"], kind: "modifier" }), "buff");
assert.equal(api.statusCategory({ tags: ["poison", "debuff"], kind: "dot" }), "dot");
assert.equal(api.statusCategory({ tags: ["debuff"], kind: "skip_turn" }), "debuff");
assert.equal(api.statusCategory({ id: "poison", stacks: 2 }), "dot", "player statuses fall back to status_defs by id");
assert.equal(api.statusCategory({ id: "haste" }), "buff");
assert.equal(api.statusCategory({ id: "unknown_status" }), "", "unknown ids stay neutral");

const many = ["a", "b", "c", "d", "e", "f", "g", "CT 残り2", "h"];
assert.deepEqual([...api.limitTags(many, 6)], ["a", "b", "c", "d", "e", "CT 残り2"]);
assert.deepEqual([...api.limitTags(["a", "CT3", "b"], 6)], ["a", "CT3", "b"]);
console.log(`combat ui 057: ${steps.length} engine charge steps and helper cases passed`);
