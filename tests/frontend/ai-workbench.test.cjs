const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("index.html", "utf8");
const start = html.indexOf("// ===== Groq AI Workbench =====");
const end = html.indexOf("</script>", start);

if (start === -1 || end === -1) {
  throw new Error("Could not locate Groq AI Workbench code");
}

const source = html.slice(start, end);

const outputIds = [
  "groq-explanation",
  "groq-impact",
  "groq-suggested-fix",
  "groq-fixed-code",
  "groq-validation",
];

function createWorkbench() {
  const elements = {};
  [
    ...outputIds,
    "groq-analyze-btn",
    "groq-ai-status",
    "groq-copy-code-btn",
    "diff",
    "ts",
    "api-base-url",
  ].forEach(id => {
    elements[id] = {
      value: "",
      textContent: "",
      disabled: false,
      listeners: {},
      addEventListener(event, callback) {
        this.listeners[event] = callback;
      },
    };
  });

  elements.diff.value = "valid backend diff";
  elements.ts.value = "interface User { name: string; }";
  elements["api-base-url"].value = "https://api.example.com";

  let copiedText = "";

  const sandbox = {
    $: id => elements[id],
    AbortController,
    setTimeout,
    clearTimeout,
    navigator: {
      clipboard: {
        async writeText(value) {
          copiedText = value;
        },
      },
    },
    fetch: async () => ({
      ok: true,
      async json() {
        return {
          model: "test-model",
          explanation: "Old explanation",
          impact: "Old impact",
          suggested_fix: "Old suggested fix",
          fixed_code: "interface User { fullName: string; }",
          validation: { valid: true, errors: [] },
        };
      },
    }),
  };

  vm.runInNewContext(source + "\nthis.getFixedCode = () => groqFixedCode;", sandbox);

  return {
    elements,
    analyze: () => elements["groq-analyze-btn"].listeners.click(),
    copy: () => elements["groq-copy-code-btn"].listeners.click(),
    getFixedCode: sandbox.getFixedCode,
    getCopiedText: () => copiedText,
  };
}

test("invalid input clears every previous AI result and generated code", async () => {
  const app = createWorkbench();

  await app.analyze();
  assert.equal(app.getFixedCode(), "interface User { fullName: string; }");

  app.elements.diff.value = "";
  await app.analyze();

  for (const id of outputIds) {
    assert.notEqual(app.elements[id].textContent, "Old explanation");
    assert.doesNotMatch(app.elements[id].textContent, /Old impact|Old suggested fix|fullName/);
  }

  assert.equal(app.getFixedCode(), "");
  await app.copy();
  assert.equal(app.getCopiedText(), "");
  assert.match(app.elements["groq-ai-status"].textContent, /No syntax-valid code/);
});

test("missing backend URL clears every previous AI result and generated code", async () => {
  const app = createWorkbench();

  await app.analyze();
  assert.equal(app.getFixedCode(), "interface User { fullName: string; }");

  app.elements["api-base-url"].value = "";
  await app.analyze();

  for (const id of outputIds) {
    assert.doesNotMatch(app.elements[id].textContent, /Old explanation|Old impact|Old suggested fix|fullName/);
  }

  assert.equal(app.getFixedCode(), "");
  await app.copy();
  assert.equal(app.getCopiedText(), "");
  assert.match(app.elements["groq-ai-status"].textContent, /No syntax-valid code/);
});
