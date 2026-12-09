import assert from "node:assert/strict";
import test from "node:test";
import { validPostContent, validPostImages } from "./postValidation.js";

test("post text counts Unicode code points and permits image-only posts", () => {
  assert.equal(validPostContent(" " + "😀".repeat(5000) + " ", 0), true);
  assert.equal(validPostContent("😀".repeat(5001), 1), false);
  assert.equal(validPostContent("  ", 0), false);
  assert.equal(validPostContent("  ", 1), true);
});

test("image selection includes retained images and accepts the exact size limit", () => {
  const png = { type: "image/png", size: 10 * 1024 * 1024 };
  assert.equal(validPostImages([png], 9), true);
  assert.equal(validPostImages([png], 10), false);
  assert.equal(validPostImages([{ ...png, size: png.size + 1 }], 0), false);
  assert.equal(validPostImages([{ ...png, type: "image/gif" }], 0), false);
  assert.equal(validPostImages([{ ...png, type: "image/jpeg" }], 0), true);
});
