const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("index.html", "utf8");

const start = html.indexOf("/* ===== Built-in analyzer ===== */");
const end = html.indexOf("/* ===== Remote inference ===== */");

if (start === -1 || end === -1 || end <= start) {
  throw new Error("Could not locate built-in analyzer in index.html");
}

const source = html.slice(start, end) + `
this.analyzer = { analyzeLocally, findChanges, parseDiff, fixCode };
`;

const sandbox = {};
vm.runInNewContext(source, sandbox);

const { analyzeLocally } = sandbox.analyzer;

test("unsupported diff must not be reported as safe", () => {
  const result = analyzeLocally("this is not a git diff", "");
  assert.equal(result.supported, false);
  assert.equal(result.breaking, false);
  assert.match(result.text, /UNSUPPORTED DIFF/);
});

test("removed field must be detected as breaking", () => {
  const diff = [
    "diff --git a/app/schemas.py b/app/schemas.py",
    "@@ -1,4 +1,3 @@",
    " class User(BaseModel):",
    "     id: int",
    "-    name: str",
    "     email: str",
  ].join("\n");

  const result = analyzeLocally(diff, "interface User {\n  id: number;\n  name: string;\n  email: string;\n}");

  assert.equal(result.supported, true);
  assert.equal(result.breaking, true);
  assert.match(result.text, /Removed field/);
});

test("field rename must be detected", () => {
  const diff = [
    "@@ -1,3 +1,3 @@",
    " class User(BaseModel):",
    "-    user_name: str",
    "+    full_name: str",
  ].join("\n");

  const result = analyzeLocally(diff, "");
  assert.match(result.text, /Renamed key/);
});

test("field type change must be detected", () => {
  const diff = [
    "@@ -1,3 +1,3 @@",
    " class Product(BaseModel):",
    "-    price: str",
    "+    price: float",
  ].join("\n");

  const result = analyzeLocally(diff, "");
  assert.match(result.text, /string.*number/);
});

test("remaining usage of a removed field must require manual review", () => {
  const diff = [
    "@@ -1,4 +1,3 @@",
    " class User(BaseModel):",
    "     id: int",
    "-    name: str",
    "     email: str",
  ].join("\n");

  const ts = [
    "interface User {",
    "  id: number;",
    "  name: string;",
    "  email: string;",
    "}",
    "function showUser(user: User) {",
    "  console.log(user.name);",
    "}",
  ].join("\n");

  const result = analyzeLocally(diff, ts);
  assert.match(result.text, /INCOMPLETE FIX/);
  assert.match(result.fixed, /user\.name/);
});


test("nested object move must update interface and property access", () => {
  const diff = [
    "+class Address(BaseModel):",
    "+    street: str",
    "+    city: str",
    "+    zip_code: str",
    " class Customer(BaseModel):",
    "     id: int",
    "-    street: str",
    "-    city: str",
    "-    zip_code: str",
    "+    address: Address",
    "     phone: str",
  ].join("\n");

  const ts = [
    "interface Customer {",
    "  id: number;",
    "  street: string;",
    "  city: string;",
    "  zip_code: string;",
    "  phone: string;",
    "}",
    "function shippingLabel(customer: Customer) {",
    "  return customer.street + customer.city + customer.zip_code;",
    "}",
  ].join("\n");

  const result = analyzeLocally(diff, ts);

  assert.equal(result.supported, true);
  assert.match(result.fixed, /interface Address/);
  assert.match(result.fixed, /address: Address/);
  assert.match(result.fixed, /customer\.address\.street/);
  assert.match(result.fixed, /customer\.address\.city/);
  assert.match(result.fixed, /customer\.address\.zip_code/);
});

test("multiple field type changes must all be detected", () => {
  const diff = [
    " class Product(BaseModel):",
    "-    id: int",
    "-    price: str",
    "-    in_stock: str",
    "+    id: str",
    "+    price: float",
    "+    in_stock: bool",
  ].join("\n");

  const ts = [
    "interface Product {",
    "  id: number;",
    "  price: string;",
    "  in_stock: string;",
    "}",
    "function getProduct(p: Product) {",
    "  return {",
    "    id: p.id,",
    "    price: parseFloat(p.price),",
    '    available: p.in_stock === "true",',
    "  };",
    "}",
  ].join("\n");

  const result = analyzeLocally(diff, ts);

  assert.equal(result.supported, true);
  assert.match(result.fixed, /id: string/);
  assert.match(result.fixed, /price: number/);
  assert.match(result.fixed, /in_stock: boolean/);
  assert.doesNotMatch(result.fixed, /parseFloat\(p\.price\)/);
  assert.doesNotMatch(result.fixed, /p\.in_stock === "true"/);
});

test("empty diff must be inconclusive, not safe", () => {
  const result = analyzeLocally("", "");
  assert.equal(result.supported, false);
  assert.equal(result.breaking, false);
  assert.match(result.text, /UNSUPPORTED DIFF/);
});

test("arbitrary malformed text must be inconclusive, not safe", () => {
  const result = analyzeLocally("random text without a valid code diff", "");
  assert.equal(result.supported, false);
  assert.equal(result.breaking, false);
  assert.match(result.text, /UNSUPPORTED DIFF/);
});

test("one-line interface with a removed field must require manual review", () => {
  const diff = [
    "@@ -1,3 +1,2 @@",
    " class User(BaseModel):",
    "     id: int",
    "-    name: str",
  ].join("\n");

  const result = analyzeLocally(
    diff,
    "interface User { id: number; name: string; }"
  );

  assert.equal(result.supported, true);
  assert.equal(result.breaking, true);
  assert.match(result.fixed, /name:\s*string/);
  assert.match(result.text, /INCOMPLETE FIX — MANUAL REVIEW REQUIRED/);
});

test("unrelated interface field must not trigger incomplete-fix warning", () => {
  const diff = [
    "@@ -1,3 +1,2 @@",
    " class User(BaseModel):",
    "     id: int",
    "-    name: str",
  ].join("\n");

  const ts = [
    "interface User {",
    "  id: number;",
    "  name: string;",
    "}",
    "interface Admin { id: number; name: string; }",
  ].join("\n");

  const result = analyzeLocally(diff, ts);

  assert.equal(result.supported, true);
  assert.doesNotMatch(result.fixed, /interface User \{[^}]*name:\s*string/);
  assert.match(result.fixed, /interface Admin \{ id: number; name: string; \}/);
  assert.doesNotMatch(result.text, /INCOMPLETE FIX/);
});
