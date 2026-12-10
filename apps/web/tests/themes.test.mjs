import test from "node:test";
import assert from "node:assert/strict";
import {
  THEMES,
  THEME_LABELS,
  THEME_TOKENS,
  THEME_CSS,
  resolveTheme,
} from "../themes.mjs";

test("all five themes exist with identical CSS token parity and fail-safe fallback", () => {
  assert.deepEqual(THEMES, ["light", "dark", "mint", "office-blue", "festive"]);
  assert.equal(resolveTheme("dark"), "dark");
  assert.equal(resolveTheme("OFFICE-BLUE"), "office-blue");
  assert.equal(resolveTheme("festive"), "festive");
  assert.equal(resolveTheme("mint"), "mint");
  assert.equal(resolveTheme("unknown"), "light");
  assert.equal(resolveTheme(null), "light");

  const lightKeys = Object.keys(THEME_TOKENS.light).sort();
  for (const name of THEMES) {
    assert.ok(THEME_LABELS[name]);
    assert.deepEqual(
      Object.keys(THEME_TOKENS[name]).sort(),
      lightKeys,
      `Theme token mismatch for ${name}`,
    );
    if (name !== "light") {
      assert.ok(THEME_CSS.includes(`[data-theme="${name}"]`));
    }
  }
});
