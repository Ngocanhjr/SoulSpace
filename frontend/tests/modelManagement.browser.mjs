// Run from frontend with PLAYWRIGHT_MODULE pointing to an installed playwright-core package.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import test from "node:test";
import {createServer} from "vite";
import {topicNames} from "../src/config/topics.js";

test("admin applies, predicts, requeues and browses topics; ordinary users cannot open management", async () => {
  const {chromium} = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || "playwright-core");
  const server = await createServer({logLevel: "error", server: {host: "127.0.0.1", port: 0}});
  let browser;
  try {
    await server.listen();
    const url = server.resolvedUrls.local[0];
    browser = await chromium.launch({executablePath: process.env.CHROMIUM_EXECUTABLE});
    const page = await browser.newPage({viewport: {width: 390, height: 844}});
    page.setDefaultTimeout(6000);
    let role = "ADMIN";
    let active = null;
    const calls = [];
    const feed = [];
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.route("**/api/**", async route => {
      const request = route.request();
      const path = new URL(request.url()).pathname.replace("/api/v1/", "");
      let data;
      if (path === "auth/me") data = {user: {id: "account", username: "tester", role}};
      else if (path === "auth/csrf") data = {token: "test"};
      else if (path === "notifications") data = {items: [], nextCursor: null, unreadCount: 0};
      else if (path === "soulspaces") {
        feed.push(new URL(request.url()).searchParams);
        data = {items: [], nextCursor: null};
      } else {
        const action = path.replace("admin/topic-classification/", "");
        calls.push(action);
        const model = {id: "visobert", name: "ViSoBERT", version: "test", threshold: 0.4, status: "AVAILABLE"};
        if (action === "models") data = [
          active || model,
          {id: "bilstm", name: "BiLSTM", status: "NOT_INSTALLED", artifactsReady: false, detail: "Thiếu model.onnx"},
          {id: "phobert_large", name: "PhoBERT-large", status: "ERROR", artifactsReady: false, detail: "Sai manifest"},
          {id: "xlm_roberta", name: "XLM-RoBERTa", status: "ERROR", artifactsReady: true, detail: "Nạp thất bại"},
        ];
        else if (action === "models/active") data = active;
        else if (action === "jobs") data = {PENDING: 1, PROCESSING: 0, COMPLETED: 0, FAILED: 1, SKIPPED: 0};
        else if (action === "models/activate") {
          assert.equal(request.postDataJSON().modelId, model.id);
          const applies = calls.filter(value => value === action).length;
          assert.equal(request.postDataJSON().reclassify, applies > 1);
          active = {...model, status: "ACTIVE", activatedAt: "2026-01-01T12:00:00Z"};
          data = active;
        } else if (action === "predict") {
          assert.deepEqual(request.postDataJSON(), {text: "Văn bản thử"});
          data = {modelId: model.id, modelVersion: model.version, threshold: 0.4, inferenceMs: 2,
            selected: ["hoc_tap"], probabilities: Object.fromEntries(Object.keys(topicNames).map(id =>
              [id, id === "hoc_tap" ? 0.9 : 0.01]))};
        } else if (action === "jobs/reclassify") {
          assert.deepEqual(request.postDataJSON(), {scope: "FAILED"});
          data = {queued: 1};
        } else throw new Error("Unexpected API path: " + path);
      }
      await route.fulfill({status: 200, contentType: "application/json", body: JSON.stringify(data)});
    });
    await page.goto(url);
    await Promise.all([
      page.waitForResponse(response => new URL(response.url()).searchParams.get("topic") === "hoc_tap"),
      page.getByRole("combobox", {name: "Chủ đề", exact: true}).selectOption("hoc_tap"),
    ]);
    await page.getByText("Empty post").waitFor();
    assert.equal(feed.at(-1).get("topic"), "hoc_tap");
    assert.equal(feed.at(-1).get("limit"), "10");
    await page.reload();
    assert.equal(await page.getByRole("combobox", {name: "Chủ đề", exact: true}).inputValue(), "hoc_tap");

    await page.getByRole("button", {name: "Account menu for tester"}).click();
    await page.getByRole("menuitem", {name: "Quản lý model"}).click();
    await page.getByText("Chưa kích hoạt model.").waitFor();
    assert.equal(await page.getByRole("radio", {name: /BiLSTM/}).isDisabled(), true);
    assert.equal(await page.getByRole("radio", {name: /PhoBERT-large/}).isDisabled(), true);
    assert.equal(await page.getByRole("radio", {name: /XLM-RoBERTa/}).isEnabled(), true);
    await page.getByText("Thiếu model.onnx").waitFor();
    await page.getByText("Nạp thất bại").waitFor();
    assert.equal(await page.getByRole("button", {name: "Apply"}).isDisabled(), true);
    await page.getByRole("radio", {name: /ViSoBERT/}).check();
    await page.getByRole("button", {name: "Apply"}).click();
    await page.getByText(/Kích hoạt lúc/).waitFor();
    await page.reload();
    await page.getByText(/Kích hoạt lúc/).waitFor();
    await page.getByRole("radio", {name: /ViSoBERT/}).check();
    await page.getByLabel("Phạm vi áp dụng").selectOption("true");
    await page.getByRole("button", {name: "Apply"}).click();
    await page.getByText("Đã kích hoạt ViSoBERT.").waitFor();
    await page.getByLabel("Văn bản thử nghiệm").fill("Văn bản thử");
    await page.getByRole("button", {name: "Predict"}).click();
    await page.getByText("Chủ đề đạt ngưỡng: Học tập").waitFor();
    assert.equal(await page.getByRole("term").count(), 21);
    await page.getByLabel("Chọn bài đăng").selectOption("FAILED");
    await page.getByRole("button", {name: "Retry"}).click();
    await page.getByText("Đã đưa 1 bài đăng vào hàng đợi.").waitFor();
    assert.equal(await page.locator("main").evaluate(el => el.scrollWidth <= el.clientWidth), true);
    const beforeReload = calls.length;
    role = "USER";
    await page.reload();
    await page.getByRole("alert").filter({hasText: "Quyền quản trị viên"}).waitFor();
    assert.equal(calls.length, beforeReload);
    assert.deepEqual(errors, []);
  } finally {
    await browser?.close();
    await server.close();
  }
});
