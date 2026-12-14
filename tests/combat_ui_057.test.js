const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("client/app.js", "utf8");
// Pulls one top-level declaration out of app.js by name, so moving functions around does not break the test.
function extract(name) {
  const constant = source.match(new RegExp(`^const ${name} = [^\\n]*;$`, "m"));
  if (constant) return constant[0];
  const start = source.search(new RegExp(`^(async )?function ${name}\\(`, "m"));
  assert(start >= 0, `missing function ${name}`);
  let depth = 0;
  for (let i = source.indexOf("{", start); i < source.length; i++) {
    if (source[i] === "{") depth++;
    else if (source[i] === "}" && --depth === 0) return source.slice(start, i + 1);
  }
  throw new Error(`unbalanced function ${name}`);
}
const names = ["PLACEHOLDER_MARK", "displayText", "chargeTurnsLeft", "chargeTimingText", "statusCategory", "limitTags",
  "powerTag", "abilityTagTexts", "enemySkillTitle", "ENEMY_SKILL_LIMIT", "enemySkillList", "renderEnemySkillTags"];
const context = {
  state: { statusDefs: { poison: { id: "poison", kind: "dot", tags: ["poison", "debuff"] }, haste: { id: "haste", kind: "modifier", tags: ["buff"] } } },
  escapeHtml: (text) => String(text).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;"),
  elementLabel: (element) => ({ physical: "物理", fire: "炎" })[element] || String(element).toUpperCase(),
};
context.escapeAttr = (value) => context.escapeHtml(value).replaceAll('"', "&quot;");
vm.createContext(context);
vm.runInContext(names.map(extract).join("\n") + `\nthis.api = {${names.join(", ")}};`, context);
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

// 057b F4 / 057c C2: one name tag per enemy skill; a lone skill keeps power, hit chance and element; placeholders never show.
const tagsOf = (html) => [...html.matchAll(/<span class="skill-tag ?([^"]*)"([^>]*)>([^<]*)<\/span>/g)]
  .map((m) => ({ cls: m[1], title: (m[2].match(/title="([^"]*)"/) || [])[1] || "", key: (m[2].match(/data-skill-detail="([^"]*)"/) || [])[1], text: m[3] }));
const skill = (n, extra = {}) => ({ id: `s${n}`, name: `技${n}`, accuracy: 70 + n, element: "fire", damage: "1d6", description: `${mark}説明${n}`, ...extra });
const lone = tagsOf(api.renderEnemySkillTags([skill(1)]));
assert.deepEqual(lone.map((t) => t.text), ["技1", "威力 1d6", "命中 71%", "炎"]);
assert.equal(lone[0].key, "0", "the name tag opens the skill detail");
assert.match(lone[0].title, /説明1.*命中 71%.*炎/);
assert(!lone[0].title.includes(mark));
const six = tagsOf(api.renderEnemySkillTags([1, 2, 3, 4, 5, 6].map((n) => skill(n))));
assert.deepEqual(six.map((t) => t.text), ["技1", "技2", "技3", "技4", "+2"]);
assert(six.slice(0, 4).every((t, i) => t.cls === "skill-name" && t.title.includes(`説明${i + 1}`) && t.title.includes(`命中 ${71 + i}%`) && t.title.includes("炎")));
assert(six[4].cls === "skill-more" && six[4].key === "rest" && six[4].title.includes("技5") && six[4].title.includes("技6"));
assert.deepEqual(tagsOf(api.renderEnemySkillTags([skill(1), skill(2)])).map((t) => t.text), ["技1", "技2"]);
assert.equal(api.renderEnemySkillTags([]), "");
assert.deepEqual(tagsOf(api.renderEnemySkillTags([skill(1, { name: `${mark}仮の技` })])).map((t) => t.text)[0], "仮の技");
// 057d: ratio damage shows as a share of max HP; zero damage shows no power; fixed damage wins over a ratio.
assert.equal(api.powerTag({ damage_max_hp_ratio: 0.2 }), "威力 最大HPの20%");
assert.equal(api.powerTag({ damage_max_hp_ratio: 0.175 }), "威力 最大HPの18%");
assert.equal(api.powerTag({ damage: "0", accuracy: 75 }), "");
assert.equal(api.powerTag({ damage: "1d6", damage_max_hp_ratio: 0.3 }), "威力 1d6");
assert.equal(api.powerTag({ damage_max_hp_ratio: 0 }), "");
assert.deepEqual([...api.abilityTagTexts([{ damage_max_hp_ratio: 0.35, accuracy: 100, element: "physical" }])], ["威力 最大HPの35%", "命中 100%", "物理"]);
assert.deepEqual(tagsOf(api.renderEnemySkillTags([{ id: "h", name: "遠吠え", damage: "0", accuracy: 75, element: "physical" }])).map((t) => t.text), ["遠吠え", "命中 75%", "物理"]);
console.log(`combat ui 057: ${steps.length} engine charge steps and helper cases passed`);
