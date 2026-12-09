// Run from frontend with PLAYWRIGHT_MODULE and CHROMIUM_EXECUTABLE set if needed.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";
import { createServer } from "vite";

test("User workspace keeps its shell through loading, navigation and account switching", async () => {
  const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || "playwright-core");
  const server = await createServer({
    logLevel: "error",
    define: { "import.meta.env.VITE_ADMIN_APP_URL": JSON.stringify("/admin-workspace/") },
    server: { host: "127.0.0.1", port: 0 },
  });
  let browser;
  try {
    await server.listen();
    const url = server.resolvedUrls.local[0];
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE });
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const feed = Promise.withResolvers();
    const profile = Promise.withResolvers();
    const errors = [];
    const fullname = "Nguyễn Minh An";
    let role = "ADMIN";
    let failFeed = false;
    const posts = Array.from({ length: 10 }, (_, index) => ({
      id: `blog-${index}`, userId: "account", username: "tester",
      content: `Post ${index}`, createdAt: "2026-01-01T12:00:00Z",
    }));
    page.setDefaultTimeout(6000);
    page.on("pageerror", error => errors.push(error.message));
    await page.route("**/admin-workspace/", route => route.fulfill({ contentType: "text/html", body: "Admin" }));
    await page.route("**/api/v1/**", async (route) => {
      const request = route.request();
      const { pathname, searchParams } = new URL(request.url());
      if (pathname === "/api/v1/auth/me") return route.fulfill({ json: { user: { id: "account", fullname, username: "tester", role } } });
      if (pathname === "/api/v1/auth/csrf") return route.fulfill({ json: { token: "test" } });
      if (pathname === "/api/v1/auth/methods") return route.fulfill({ json: { passwordEnabled: true } });
      if (pathname === "/api/v1/notifications") return route.fulfill({ json: { items: [], unreadCount: 0, nextCursor: null } });
      if (pathname === "/api/v1/users/account") {
        await profile.promise;
        return route.fulfill({ json: { id: "account", fullname, username: "tester" } });
      }
      if (pathname === "/api/v1/soulspaces") {
        assert.equal(searchParams.has("topic"), false);
        assert.equal(searchParams.get("limit"), "10");
        if (failFeed) return route.abort("internetdisconnected");
        if (searchParams.has("cursor")) return route.fulfill({ json: { items: [{ ...posts[0], id: "extra", content: "Extra post" }], nextCursor: null } });
        await feed.promise;
        return route.fulfill({ json: { items: posts, nextCursor: "more" } });
      }
      if (pathname.endsWith("/like")) return route.fulfill({ json: { liked: request.postDataJSON().liked, likesCount: 1 } });
      if (pathname.endsWith("/comments") || pathname.endsWith("/all") || pathname.endsWith("/shared-blogs")) return route.fulfill({ json: [] });
      return route.fulfill({ status: 404, json: {} });
    });

    await page.goto(url);
    const skeleton = page.locator('[data-skeleton="post"]');
    await skeleton.waitFor({ state: "attached" });
    await page.waitForFunction(() => getComputedStyle(document.querySelector('[data-skeleton="post"]')).opacity === "1");
    assert.equal(await page.getByRole("combobox", { name: "Chủ đề", exact: true }).count(), 0);
    feed.resolve();
    await page.getByText("Post 0", { exact: true }).waitFor();
    await skeleton.waitFor({ state: "detached" });
    const navigation = await page.locator("nav").first().elementHandle();
    const account = page.getByRole("button", { name: "Account menu for tester" });

    for (const width of [390, 768, 1280, 1440, 1920]) {
      await page.setViewportSize({ width, height: 844 });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false);
    }

    await page.getByRole("button", { name: "Like", exact: true }).first().click();
    await page.getByRole("button", { name: "Unlike", exact: true }).first().waitFor();
    await page.getByRole("button", { name: "Comments", exact: true }).first().click();
    const dialog = page.getByRole("dialog", { name: "Comments" });
    await dialog.waitFor();
    await page.keyboard.press("Escape");
    await dialog.waitFor({ state: "detached" });
    await page.getByRole("button", { name: "Load more" }).click();
    await page.getByText("Extra post").waitFor();

    await account.click();
    await page.getByText(fullname, { exact: true }).waitFor();
    const switchToAdmin = page.getByRole("menuitem", { name: "Chuyển sang quản trị" });
    assert.equal(await switchToAdmin.getAttribute("href"), `${url}admin-workspace/#/dashboard`);
    await page.getByRole("menuitem", { name: "Trang cá nhân" }).click();
    await page.locator('[data-skeleton="profile"]').waitFor({ state: "attached" });
    assert.equal(await page.locator("nav").first().evaluate((element, initial) => element === initial, navigation), true);
    profile.resolve();
    await page.getByRole("heading", { name: fullname }).waitFor();

    failFeed = true;
    await page.getByRole("link", { name: "home" }).click();
    await page.getByRole("alert").filter({ hasText: "Unable to load posts." }).waitFor();
    failFeed = false;
    await page.getByRole("button", { name: "Try again" }).click();
    await page.getByText("Post 0", { exact: true }).waitFor();

    await account.click();
    await switchToAdmin.click();
    await page.waitForURL(`${url}admin-workspace/#/dashboard`);
    role = "USER";
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(url);
    await account.click();
    assert.equal(await switchToAdmin.count(), 0);
    assert.equal(await page.getByRole("menu").evaluate(menu => getComputedStyle(menu).animationName), "none");
    assert.deepEqual(errors, []);
  } finally {
    await browser?.close();
    await server.close();
  }
});
