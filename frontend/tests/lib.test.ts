import assert from "node:assert/strict";
import { test } from "node:test";
import { accuracy, bytes, pageList, seconds } from "../lib/format.ts";
import { countPages, modelsForMode } from "../lib/selection.ts";
import type { Model } from "../lib/types.ts";

test("formats measurements", () => {
  assert.equal(bytes(1536), "1.5 KB");
  assert.equal(seconds(0.0034), "3.4 ms");
  assert.equal(seconds(0.25), "250 ms");
  assert.equal(seconds(119.9), "2 min 0 s");
  assert.equal(seconds(null), "–");
  assert.equal(accuracy(0.99996), "99.9%");
  assert.equal(accuracy(1), "100.0%");
  assert.equal(pageList([1, 2, 3, 7, 9, 10]), "1–3, 7, 9–10");
});

test("counts selected pages like the backend does", () => {
  assert.equal(countPages({ kind: "first", first: 9 }, 5), 5);
  assert.equal(countPages({ kind: "range", ranges: "1-3, 2, 5" }, 5), 4);
  for (const ranges of ["", "0", "4-2", "1-9", "a", "1-"]) {
    assert.equal(countPages({ kind: "range", ranges }, 5), null, ranges);
  }
});

test("keeps compatible models and otherwise suggests two", () => {
  const model = (id: string, modes: string[], available = true) => ({ id, modes, available }) as Model;
  const models = [
    model("a", ["text"]), model("b", ["ocr"]), model("c", ["ocr"], false), model("d", ["ocr"]), model("e", ["ocr"]),
  ];
  assert.deepEqual(modelsForMode(models, ["a", "e"], "ocr"), ["e"]);
  assert.deepEqual(modelsForMode(models, ["a"], "ocr"), ["b", "d"]);
});
