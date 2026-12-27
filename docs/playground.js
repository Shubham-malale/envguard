"use strict";

// A small teaching example for the fixed Web API schema. The CLI is authoritative.
function inspectSample(text, kit) {
  const lines = text.split(/\r\n?|\n/);
  const found = new Map();
  const defaults = new Map(kit.sample.split("\n").map(line => line.split("=")));
  const problem = (exit, message, label, fix) => ({exit, message, label, next: fix.join("\n")});
  function change(index, value) {
    const copy = lines.slice();
    if (value === null) copy.splice(index, 1);
    else copy[index] = value;
    return copy;
  }
  for (const [i, line] of lines.entries()) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const pos = trimmed.indexOf("=");
    const key = trimmed.slice(0, pos).trim();
    if (pos < 1 || !/^[A-Za-z_][A-Za-z0-9_.-]*$/.test(key)) {
      return problem(2, "Line " + (i + 1) + " needs KEY=value.", "Remove malformed line", change(i, null));
    }
    if (found.has(key)) {
      return problem(2, "Duplicate key on line " + (i + 1) + ".", "Remove duplicate", change(i, null));
    }
    const value = trimmed.slice(pos + 1).trim().replace(/^(["'])(.*)\1$/, "$2");
    found.set(key, {i, value});
  }
  for (const [key, rule] of Object.entries(kit.schema)) {
    const entry = found.get(key);
    if (!entry && rule.required) {
      return problem(1, key + " is missing.", "Append blank key", [...lines, key + "="]);
    }
    if (!entry || (!entry.value && !rule.required)) continue;
    const {i, value} = entry;
    let error = "";
    if (!value) error = key + " needs a value.";
    else if (rule.type === "int" && (!/^[+-]?[0-9]+$/.test(value) ||
             Number(value) < rule.min || Number(value) > rule.max)) {
      error = key + " must be between " + rule.min + " and " + rule.max + ".";
    } else if (rule.enum && !rule.enum.includes(value)) {
      error = key + " is outside its allowed choices.";
    } else if (rule.type === "bool" && !/^(true|false|yes|no|0|1)$/i.test(value)) {
      error = key + " needs a boolean.";
    } else if (rule.type === "url") {
      try {
        const url = new URL(value);
        if (!/^https?:\/\/[^/]/i.test(value) || /[\s\\\x00-\x1f]/.test(value) ||
            /^https?:\/\/[^/?#]*:(?:[/?#]|$)/i.test(value) || !url.hostname || url.port === "0") {
          error = "Invalid HTTP(S) URL.";
        }
      } catch { error = "Invalid HTTP(S) URL."; }
    }
    if (error) {
      return problem(1, error, "Use sample " + key, change(i, key + "=" + defaults.get(key)));
    }
  }
  for (const [name, entry] of found) {
    if (!Object.hasOwn(kit.schema, name)) {
      return problem(1, "Unexpected key on line " + (entry.i + 1) + ".", "Remove extra key", change(entry.i, null));
    }
  }
  return {exit: 0, message: "All sample checks passed.", label: "Try a missing key",
    next: kit.sample.split("\n").slice(0, -1).join("\n")};
}

const recipes = {
  starter: ["validate", "demo.env", "schema.json",
    "Check the starter data against its schema. Change the rules and placeholders together as your app evolves."],
  diff: ["diff", "ci.env", ".env.example",
    "Compare names only. Both files must have the same keys. Empty template values are fine. To track .env.example, check your ignore rules first."],
  schema: ["validate", "ci.env", ".env.schema.json",
    "Check types, required values and bounds. Commit the schema with a sanitized ci.env. Verify both files are tracked."]
};

function setupFor(template, id) {
  const [mode, file, reference, note] = recipes[id];
  const flag = mode === "diff" ? "--example" : "--schema";
  const workflow = template.replace("mode: 'validate'", "mode: '" + mode + "'")
    .replace("file: 'demo.env'", "file: '" + file + "'")
    .replace("reference: 'schema.json'", "reference: '" + reference + "'");
  const local = ["python", "-m", "envguard", mode, "--env", file, flag, reference, "--strict", "--fail-on-extra", "--json"];
  return {workflow, local: local.join(" "), note};
}

function showDemo() {
  const byId = id => document.getElementById(id);
  const all = selector => document.querySelectorAll(selector);
  const presets = JSON.parse(byId("presets").textContent);
  const valid = presets.api.sample;
  const cases = {
    port: valid.replace("8080", "70000"),
    missing: valid.split("\n").slice(0, -1).join("\n"),
    duplicate: valid.replace("8080", "8080\nPORT=9000"),
    valid
  };
  const sample = byId("sample");
  let result;
  function refresh() {
    result = inspectSample(sample.value, presets.api);
    byId("exit").textContent = "Exit " + result.exit;
    byId("exit").parentElement.classList.toggle("ok", result.exit === 0);
    byId("message").textContent = result.message;
    byId("repair").textContent = result.label + " →";
    all("[data-case]").forEach(el => el.setAttribute("aria-pressed", String(cases[el.dataset.case] === sample.value)));
  }
  function setSample(text) {
    sample.value = text;
    refresh();
  }
  sample.addEventListener("input", refresh);
  all("[data-case]").forEach(el => el.onclick = () => setSample(cases[el.dataset.case]));
  byId("reset").onclick = () => setSample(cases.port);
  byId("repair").onclick = () => setSample(result.next);
  setSample(cases.port);

  function chooseKit(id) {
    const kit = presets[id];
    byId("fixture").textContent = kit.sample + "\n";
    byId("rules").textContent = JSON.stringify(kit.schema, null, 2) + "\n";
    byId("kitnote").textContent = kit.note;
    const bundle = byId("bundle");
    bundle.href = "envguard-" + id + ".zip";
    const label = document.querySelector('[data-kit="' + id + '"]').textContent;
    bundle.textContent = "Download " + label + " kit ↓";
    all("[data-kit]").forEach(el => el.setAttribute("aria-pressed", String(el.dataset.kit === id)));
  }
  all("[data-kit]").forEach(el => el.onclick = () => chooseKit(el.dataset.kit));
  chooseKit("api");

  const originalWorkflow = byId("workflow").textContent;
  function switchRecipe() {
    const setup = setupFor(originalWorkflow, byId("recipe").value);
    byId("workflow").textContent = setup.workflow;
    byId("local-command").textContent = setup.local;
    byId("recipe-note").textContent = setup.note;
  }
  byId("recipe").onchange = switchRecipe;
  switchRecipe();

  all("[data-save]").forEach(button => {
    button.onclick = () => {
      const name = button.dataset.save;
      const files = {fixture: "demo.env", rules: "schema.json", workflow: "envguard.yml"};
      const body = byId(name).textContent.trimEnd() + "\n";
      const blob = new Blob([body], {type: name === "rules" ? "application/json" : "text/plain"});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = files[name];
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    };
  });
  all("[data-copy]").forEach(button => {
    const original = button.textContent;
    let reset;
    button.onclick = async () => {
      const block = byId(button.dataset.copy);
      try {
        await navigator.clipboard.writeText(block.textContent);
        button.textContent = "Copied ✓";
      } catch {
        const range = document.createRange();
        range.selectNodeContents(block);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.textContent = "Press Ctrl/Cmd+C";
      }
      clearTimeout(reset);
      reset = setTimeout(() => { button.textContent = original; }, 2200);
    };
  });
}

if (typeof document !== "undefined") showDemo();
if (typeof module !== "undefined") module.exports = {inspectSample, setupFor};
