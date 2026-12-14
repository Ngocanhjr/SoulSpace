import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import pathlib
import re
import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
import requests

from fixture import A, B, BASE, ROOT, RUNTIME, blog, checked, csrf, login, notification, reset, sql

WEB = "http://127.0.0.1:15173"
API = "/api/v1"
FEED = f"{API}/soulspaces"
NOTES = f"{API}/notifications"
CATALOG = ROOT.parent / "Perfective_Maintenance"


class Evidence:
    def __init__(self, feature, phase):
        self.folder = CATALOG / feature / phase
        self.phase = phase
        self.events = []
        self.results = []

    def api(self, session, method, path, *, expect_status=200, **kwargs):
        response = session.request(method, BASE + path, timeout=12, **kwargs)
        try:
            body = response.json()
        except ValueError:
            body = response.text
        self.events.append({
            "method": method, "path": response.request.path_url, "status": response.status_code,
            "response_bytes": len(response.content), "cache_control": response.headers.get("Cache-Control"),
            "response": body,
        })
        assert response.status_code == expect_status, f"{method} {path}: HTTP {response.status_code}, expected {expect_status}"
        return body

    def case(self, code, test):
        try:
            outcome = test()
            status, detail = outcome if isinstance(outcome, tuple) else ("Đạt", outcome)
        except Exception as failure:
            status, detail = "Không đạt", str(failure).split("Aria snapshot:")[0].strip()[:750]
        self.results.append({"mã": code, "trạng thái": status, "quan sát": detail})
        print(code, status, detail, flush=True)

    def screenshot(self, page, name):
        page.screenshot(path=self.folder / "Images" / f"{name}.png", animations="disabled")

    def finish(self, metrics):
        for location, content in [
            ("Tests/Ket-qua.json", {"giai_đoạn": self.phase, "môi_trường": metrics, "ca": self.results}),
            ("Logs/API.json", self.events),
        ]:
            (self.folder / location).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return any(result["trạng thái"] == "Không đạt" for result in self.results)


def sign_in(page, password):
    page.goto(WEB + "/", wait_until="domcontentloaded")
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_placeholder("Username", exact=True).fill(A)
    page.get_by_placeholder("Password", exact=True).fill(password)
    with page.expect_response(lambda r: r.url.endswith("/api/v1/auth/log-in") and r.request.method == "POST") as event:
        page.locator('button[type="submit"]').click()
    assert event.value.status == 200
    page.wait_for_url(lambda url: urlsplit(url).fragment in ("/", "/home"))
    expect(page.get_by_role("button", name="Notifications", exact=False).first).to_be_visible()


def run_ht01(e, page, a, b, aid, bid):
    own = f"{API}/blogs/{aid}/all"
    base = e.phase == "Before"
    posts = page.locator(".profile-posts article")
    keyword = page.get_by_role("searchbox", name="Search your posts")
    visibility = page.get_by_role("combobox", name="Visibility", exact=True)

    def ui():
        page.goto(WEB + "/#/user", wait_until="domcontentloaded")
        expect(posts).to_have_count(23)
        expect(page.get_by_text("Aurora 100%_ — private A", exact=True)).to_be_visible()
        if base:
            expect(keyword).to_have_count(0)
            expect(visibility).to_have_count(0)
            e.screenshot(page, "01-bai-ca-nhan")
            return "Chưa hỗ trợ", "23 bài của A. Giao diện không có ô tìm và bộ lọc quyền xem."
        expect(keyword).to_be_visible()
        expect(visibility).to_be_visible()
        e.screenshot(page, "01-bai-ca-nhan")
        keyword.fill("aURorA")
        visibility.select_option("false")
        page.get_by_role("button", name="Apply filters").click()
        expect(posts).to_have_count(1)
        expect(posts.first).to_contain_text("Aurora 100%_ — private A")
        e.screenshot(page, "02-tim-loc-rieng-tu")
        keyword.fill("chuoi-khong-ton-tai")
        page.get_by_role("button", name="Apply filters").click()
        expect(posts).to_have_count(0)
        expect(page.get_by_text("No matching posts", exact=True)).to_be_visible()
        e.screenshot(page, "03-khong-khop")
        page.get_by_role("button", name="Clear filters").click()
        expect(posts).to_have_count(23)
        return "Kết hợp từ khóa với quyền riêng tư còn 1 bài. Từ khóa không khớp trả 0. Xóa điều kiện khôi phục 23."

    def query():
        path = own + "?q=%20aURorA%20&published=false"
        rows = e.api(a, "GET", path)
        if base:
            assert len(rows) == 23
            return "Chưa hỗ trợ", "API trả đủ 23 bài khi gửi q và published."
        assert [row["id"] for row in rows] == [blog(24)]
        for suffix, want in [("?q=100%25_&published=true", [blog(22)]),
                             ("?q=100%25_", [blog(24), blog(22)]),
                             ("?q=zzzzz", []), ("?q=%20%20", [blog(24)] + [blog(i) for i in range(22, 0, -1)])]:
            assert [row["id"] for row in e.api(a, "GET", own + suffix)] == want
        return "Từ khóa bỏ khoảng trắng hai đầu, không phân biệt hoa thường, khớp ký tự % và _ theo nghĩa đen. Công khai, riêng tư, tất cả và rỗng đều đúng."

    def privacy():
        e.api(a, "GET", f"{API}/blogs/{bid}/all?q=Aurora&published=false", expect_status=403)
        e.api(b, "GET", own, expect_status=403)
        assert [row["id"] for row in e.api(a, "GET", f"{API}/blogs/{bid}/blogs")] == [blog(23)]
        return "Truy vấn danh sách riêng khác chủ sở hữu trả 403, hồ sơ công khai B chỉ có bài 23."

    def invalid():
        if base:
            return "Chưa hỗ trợ", "Bản gốc chưa xử lý tham số tìm lọc."
        e.api(a, "GET", own + "?published=other", expect_status=400)
        e.api(a, "GET", own + "?q=" + "a" * 201, expect_status=400)
        return "Trạng thái ngoài true/false và từ khóa dài 201 ký tự trả HTTP 400."

    e.case("HT01-01", ui)
    e.case("HT01-02", query)
    e.case("HT01-03", privacy)
    e.case("HT01-04", invalid)


def run_ht02(e, page, a, aid, bid):
    base = e.phase == "Before"
    posts = page.locator('a[aria-label^="View profile of"]')
    load = page.get_by_role("button", name="Load more", exact=True)

    def ui():
        page.goto(WEB + "/", wait_until="domcontentloaded")
        expect(posts).to_have_count(23 if base else 10)
        if base:
            expect(load).to_have_count(0)
            e.screenshot(page, "01-tai-toan-bo")
            return "Chưa hỗ trợ", "Trang Home dựng 23 thẻ trong lần đầu và không có nút Load more."
        load.scroll_into_view_if_needed()
        e.screenshot(page, "01-dot-dau")
        load.click()
        expect(posts).to_have_count(20)
        load.scroll_into_view_if_needed()
        e.screenshot(page, "02-dot-hai")
        load.click()
        expect(posts).to_have_count(23)
        expect(load).to_have_count(0)
        posts.last.scroll_into_view_if_needed()
        e.screenshot(page, "03-dot-cuoi")
        return "Số thẻ tích lũy 10, 20, 23. Nút biến mất khi hết bài."

    def api_pages():
        first = e.api(a, "GET", FEED + "?limit=10")
        if base:
            assert isinstance(first, list) and len(first) == 23
            return "Chưa hỗ trợ", "HTTP 200 trả một mảng 23 bài dù gửi limit=10."
        assert first["nextCursor"]
        second = e.api(a, "GET", FEED + "?limit=10&cursor=" + first["nextCursor"])
        assert second["nextCursor"]
        third = e.api(a, "GET", FEED + "?limit=10&cursor=" + second["nextCursor"])
        counts = [len(part["items"]) for part in [first, second, third]]
        assert counts == [10, 10, 3] and third["nextCursor"] is None
        ids = [row["id"] for part in [first, second, third] for row in part["items"]]
        assert ids == [blog(i) for i in range(23, 0, -1)]
        assert len(set(ids)) == 23
        assert all(row["published"] for part in [first, second, third] for row in part["items"])
        return "API trả 10/10/3. Cùng thời điểm tạo, 23 UUID duy nhất theo thứ tự giảm dần. Không thấy bài riêng tư."

    def compatibility():
        older = e.api(a, "GET", FEED)
        assert isinstance(older, list) and len(older) == 23
        path = f"{API}/blogs/{bid}/blogs"
        assert [row["id"] for row in e.api(a, "GET", path)] == [blog(23)]
        page.goto(WEB + f"/#/user/{bid}", wait_until="domcontentloaded")
        expect(page.get_by_text("Feed demo 23", exact=True)).to_be_visible()
        expect(load).to_have_count(0)
        return "Feed không truyền limit và hồ sơ công khai tiếp tục nhận mảng. Hồ sơ B hiển thị 1 bài."

    def boundaries():
        if base:
            return "Chưa hỗ trợ", "Bản gốc chưa có cursor, giới hạn trang hoặc chỉ báo hết trang."
        for path in ["?limit=0", "?limit=51", "?limit=bad", "?limit=10&cursor=invalid"]:
            e.api(a, "GET", FEED + path, expect_status=400)
        assert len(e.api(a, "GET", FEED + "?limit=50")["items"]) == 23
        try:
            sql(f"UPDATE blogs SET published=false WHERE id IN ('{blog(1)}','{blog(2)}','{blog(3)}');")
            first = e.api(a, "GET", FEED + "?limit=10")
            second = e.api(a, "GET", FEED + "?limit=10&cursor=" + first["nextCursor"])
            assert len(first["items"]) == len(second["items"]) == 10 and second["nextCursor"] is None
            sql(f"UPDATE blogs SET published=false WHERE id BETWEEN '{blog(1)}' AND '{blog(23)}';")
            empty = e.api(a, "GET", FEED + "?limit=10")
            assert empty == {"items": [], "nextCursor": None}
        finally:
            sql(f"UPDATE blogs SET published=true WHERE id BETWEEN '{blog(1)}' AND '{blog(23)}';")
        return "0 bài trả mảng rỗng; 20 bài trả 10/10 và dừng. Giới hạn 0, 51, chuỗi không phải số và cursor lỗi trả 400."

    def retries():
        if base:
            return "Chưa hỗ trợ", "Giao diện bản gốc không có thao tác tải thêm."
        calls = []

        def one_error(route):
            calls.append(route.request.url)
            route.abort("failed")

        pattern = re.compile(r"/api/v1/soulspaces\?.*cursor=")
        page.goto(WEB + "/", wait_until="domcontentloaded")
        expect(posts).to_have_count(10)
        load.scroll_into_view_if_needed()
        page.route(pattern, one_error)
        load.evaluate("(button) => { button.click(); button.click(); }")
        alert = page.get_by_role("alert")
        expect(alert).to_be_visible()
        load.evaluate("(button) => button.parentElement.scrollIntoView({block: 'end'})")
        expect(alert).to_be_in_viewport(ratio=1)
        expect(load).to_be_in_viewport(ratio=1)
        expect(posts).to_have_count(10)
        assert len(calls) == 1
        e.screenshot(page, "04-loi-tai-them")
        page.unroute(pattern, one_error)
        with page.expect_response(lambda response: pattern.search(response.url)) as event:
            load.evaluate("(button) => { button.click(); button.click(); }")
        assert event.value.status == 200
        expect(posts).to_have_count(20)
        expect(page.get_by_role("alert")).to_have_count(0)
        return "Ngắt một request tải thêm tại trình duyệt. Hai lần bấm liên tiếp chỉ bắt đầu một lượt. 10 bài cũ vẫn còn; thử lại nhận đúng 10 bài mới."

    e.case("HT02-01", ui)
    e.case("HT02-02", api_pages)
    e.case("HT02-03", compatibility)
    e.case("HT02-04", boundaries)
    e.case("HT02-05", retries)


def run_ht03(e, page, a, b):
    base = e.phase == "Before"
    bell = page.get_by_role("button", name="Notifications", exact=False).first
    bulk = page.get_by_role("menuitem", name="Mark all as read")

    def open_panel():
        page.goto(WEB + "/", wait_until="domcontentloaded")
        expect(bell).to_have_accessible_name("Notifications (23 unread)")
        bell.press("Enter")
        expect(page.get_by_role("menu")).to_be_visible()
        expect(page.get_by_role("menuitem", name="Load more")).to_be_visible()

    def ui():
        open_panel()
        expect(page.get_by_role("img", name="Unread")).to_have_count(19)
        if base:
            expect(bulk).to_have_count(0)
            e.screenshot(page, "01-truoc-thao-tac")
            page.get_by_role("menuitem").filter(has_text="reposted your post.").nth(1).press("Enter")
            page.wait_for_url("**/post/**")
            expect(bell).to_have_accessible_name("Notifications (22 unread)")
            return "Chưa hỗ trợ", "Menu không có lệnh hàng loạt. Chọn một thông báo chưa đọc làm badge 23 giảm còn 22 và mở bài."
        expect(bulk).to_be_enabled()
        e.screenshot(page, "01-truoc-thao-tac")
        with page.expect_response(lambda r: r.url.endswith("/notifications/read-all") and r.request.method == "PATCH") as mutation:
            bulk.press("Enter")
        response = mutation.value
        e.events.append({"method": "PATCH", "path": urlsplit(response.url).path,
                         "status": response.status, "response": response.json()})
        assert response.ok and response.json()["updatedCount"] == 23
        expect(bell).to_have_accessible_name("Notifications")
        expect(bulk).to_be_disabled()
        expect(page.get_by_role("img", name="Unread")).to_have_count(0)
        e.screenshot(page, "02-da-doc")
        page.reload(wait_until="domcontentloaded")
        expect(bell).to_have_accessible_name("Notifications")
        bell.press("Enter")
        expect(page.get_by_role("menuitem", name="Load more")).to_be_visible()
        expect(page.get_by_role("img", name="Unread")).to_have_count(0)
        e.screenshot(page, "03-sau-tai-lai")
        return "Một PATCH cập nhật 23 mục. Badge và dấu chưa đọc biến mất. Tải lại vẫn giữ trạng thái."

    def state():
        first = e.api(a, "GET", NOTES)
        other = e.api(b, "GET", NOTES)
        second = e.api(a, "GET", NOTES + "?cursor=" + first["nextCursor"])
        rows = first["items"] + second["items"]
        assert len(rows) == 24 and len(first["items"]) == 20 and len(second["items"]) == 4
        assert other["unreadCount"] == 1
        assert all(row["id"] != notification(25) for row in rows)
        assert first["unreadCount"] == (22 if base else 0)
        assert sum(row["readAt"] is None for row in second["items"]) == (4 if base else 0)
        first_original = next(row for row in rows if row["id"] == notification(24))
        assert first_original["readAt"] == "2025-01-26T00:00:00Z"
        if base:
            return "Chưa hỗ trợ", "Sau lệnh từng mục, còn 22 chưa đọc, gồm cả 4 mục chưa tải. B có 1."
        counts = sql(f"SELECT read_at IS NULL FROM notifications WHERE id='{notification(25)}';")
        assert counts == "t"
        return "Đọc cả 4 mục trang hai. B vẫn có 1 chưa đọc. Mục ẩn vẫn chưa đọc và dấu thời gian cũ được giữ."

    def idempotent():
        if base:
            return "Chưa hỗ trợ", "Bản gốc chưa có lệnh hàng loạt."
        before = e.api(a, "GET", NOTES)["items"]
        headers = {"X-CSRF-TOKEN": csrf(a)}
        repeated = e.api(a, "PATCH", NOTES + "/read-all", headers=headers)
        assert repeated["updatedCount"] == 0
        assert e.api(a, "GET", NOTES)["items"] == before
        e.api(a, "PATCH", NOTES + "/read-all", expect_status=403)
        anonymous = requests.Session()
        e.api(anonymous, "PATCH", NOTES + "/read-all", headers={"X-CSRF-TOKEN": csrf(anonymous)}, expect_status=401)
        reset()
        another = requests.Session()
        another.cookies.update(a.cookies)
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(e.api, client, "PATCH", NOTES + "/read-all", headers=headers)
                     for client in (a, another)]
            assert sorted(task.result()["updatedCount"] for task in tasks) == [0, 23]
        return "Gọi lại đổi 0 mục và giữ readAt. Hai yêu cầu đồng thời trả 0 và 23. Thiếu CSRF nhận 403; khách có CSRF nhận 401."

    def failure():
        if base:
            return "Chưa hỗ trợ", "Bản gốc chưa có thao tác để thử lỗi truyền tải."
        reset()
        open_panel()
        pattern = "**/api/v1/notifications/read-all"
        page.route(pattern, lambda route: route.abort("failed"), times=1)
        bulk.press("Enter")
        alert = page.get_by_role("menu").get_by_role("alert")
        expect(alert).to_be_in_viewport()
        expect(bell).to_have_accessible_name("Notifications (23 unread)")
        expect(bulk).to_be_enabled()
        assert e.api(a, "GET", NOTES)["unreadCount"] == 23
        e.screenshot(page, "04-loi-cap-nhat")
        single = e.api(a, "PATCH", NOTES + f"/{notification(23)}/read", headers={"X-CSRF-TOKEN": csrf(a)})
        assert single["readAt"] and e.api(a, "GET", NOTES)["unreadCount"] == 22
        return "Ngắt PATCH tại trình duyệt. Menu báo lỗi, badge và server vẫn 23. API đánh dấu từng mục tiếp tục giảm còn 22."

    e.case("HT03-01", ui)
    e.case("HT03-02", state)
    e.case("HT03-03", idempotent)
    e.case("HT03-04", failure)


def create_regression(e, a):
    payload = {"content": (None, "Maintenance regression demo"), "published": (None, "true")}
    created = e.api(a, "POST", API + "/blogs", files=payload, headers={"X-CSRF-TOKEN": csrf(a)})
    post_id = created.get("blogId") or created.get("id")
    assert post_id, "Create did not return post identifier"
    e.api(a, "DELETE", f"{API}/blogs/{post_id}", headers={"X-CSRF-TOKEN": csrf(a)})
    return "Tạo và xóa bài qua API trả HTTP 200."


def regression(e, a, b, aid):
    post_id = blog(999)
    sql(f"DELETE FROM blogs WHERE id='{post_id}'; INSERT INTO blogs(id,author_id,content,published) VALUES "
        f"('{post_id}','{aid}','Maintenance regression demo',true);")
    try:
        path = f"{API}/blogs/{post_id}"
        assert e.api(b, "GET", path)["content"] == "Maintenance regression demo"
        assert any(row["id"] == post_id for row in e.api(b, "GET", f"{API}/blogs/{aid}/blogs"))
        headers = {"X-CSRF-TOKEN": csrf(b)}
        assert e.api(b, "POST", path + "/like", json={"liked": True}, headers=headers)["liked"]
        e.api(b, "POST", path + "/comments", json={"content": "Maintenance demo comment"}, headers=headers)
        assert len(e.api(a, "GET", path + "/comments")) == 1
        e.api(b, "POST", path + "/share", json={}, headers=headers)
        detail = e.api(b, "GET", path)
        assert detail["likesCount"] == detail["commentsCount"] == detail["sharesCount"] == 1
        assert detail["sharedByMe"]
        return "Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước."
    finally:
        sql(f"DELETE FROM blogs WHERE id='{post_id}';")


def integration_flow(output, page, a, b, aid, bid):
    reset()
    path = output / "Lien-thong"
    path.mkdir(exist_ok=False)
    bridge = Evidence("HT01", "After")
    bridge.folder = path
    second_page_post = blog(13)

    def flow():
        notes_before = bridge.api(b, "GET", NOTES)["unreadCount"]
        page.goto(WEB + "/", wait_until="domcontentloaded")
        cards = page.locator('a[aria-label^="View profile of"]')
        expect(cards).to_have_count(10)
        page.get_by_role("button", name="Load more", exact=True).click()
        expect(cards).to_have_count(20)
        post = page.get_by_text("Feed demo 13", exact=True)
        expect(post).to_be_visible()
        post_card = post.locator("..")
        like = post_card.get_by_role("button", name="Like", exact=True)
        with page.expect_response(lambda r: r.url.endswith(f"/blogs/{second_page_post}/like")
                                  and r.request.method == "POST") as changed:
            like.click()
        assert changed.value.ok and changed.value.json()["liked"]
        bridge.events.append({"method": "POST", "path": urlsplit(changed.value.url).path,
                              "status": changed.value.status, "response": changed.value.json()})
        expect(post_card.get_by_role("button", name="Unlike", exact=True)).to_be_visible()
        page.goto(WEB + "/#/user", wait_until="domcontentloaded")
        page.get_by_role("searchbox", name="Search your posts").fill("Aurora")
        page.get_by_role("combobox", name="Visibility", exact=True).select_option("false")
        page.get_by_role("button", name="Apply filters").click()
        cards_in_profile = page.locator(".profile-posts article")
        expect(cards_in_profile).to_have_count(1)
        expect(cards_in_profile).to_contain_text("Aurora 100%_ — private A")
        bell = page.get_by_role("button", name="Notifications", exact=False).first
        expect(bell).to_have_accessible_name("Notifications (23 unread)")
        bell.press("Enter")
        bulk = page.get_by_role("menuitem", name="Mark all as read")
        expect(bulk).to_be_enabled()
        with page.expect_response(lambda r: r.url.endswith("/notifications/read-all") and
                                  r.request.method == "PATCH") as marked:
            bulk.press("Enter")
        assert marked.value.ok and marked.value.json()["updatedCount"] == 23
        bridge.events.append({"method": "PATCH", "path": urlsplit(marked.value.url).path,
                              "status": marked.value.status, "response": marked.value.json()})
        expect(bell).to_have_accessible_name("Notifications")
        expect(cards_in_profile).to_have_count(1)
        page.screenshot(path=path / "01-lien-thong.png", animations="disabled")
        assert bridge.api(a, "GET", NOTES)["unreadCount"] == 0
        assert bridge.api(b, "GET", NOTES)["unreadCount"] == notes_before
        page.goto(WEB + "/", wait_until="domcontentloaded")
        expect(cards).to_have_count(10)
        assert any(item["id"] == second_page_post and aid in item["likedUserIds"]
                   for item in bridge.api(a, "GET", f"{API}/blogs/{aid}/all"))
        assert [item["id"] for item in bridge.api(a, "GET", f"{API}/blogs/{bid}/blogs")] == [blog(23)]
        return ("Tải đến 20 bài, thích bài ở đợt hai, lọc một bài riêng tư rồi đánh dấu 23 thông báo "
                "ngay trên My Space. Bộ lọc giữ kết quả trong lúc cập nhật, hồ sơ B và số chưa đọc "
                "của B giữ nguyên. Quay về Home bắt đầu lại với 10 bài.")

    bridge.case("IT-01", flow)
    try:
        bridge.api(a, "POST", f"{API}/blogs/{second_page_post}/like", json={"liked": False},
                   headers={"X-CSRF-TOKEN": csrf(a)})
    finally:
        reset()
    for name, contents in [("Ket-qua.json", bridge.results), ("API.json", bridge.events)]:
        (path / name).write_text(json.dumps(contents, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return bridge.results[0]["trạng thái"] != "Đạt"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["Before", "After"])
    parser.add_argument("features", nargs="+", choices=["HT01", "HT02", "HT03"])
    parser.add_argument("--output", type=pathlib.Path)
    parser.add_argument("--integration", action="store_true")
    args = parser.parse_args()
    global CATALOG
    if args.output:
        CATALOG = args.output
        for feature in args.features:
            for folder in ("Images", "Tests", "Logs"):
                (CATALOG / feature / args.phase / folder).mkdir(parents=True, exist_ok=True)
    identity = json.loads((RUNTIME / "fixture-identity.json").read_text(encoding="utf-8"))
    any_failed = False
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        a, aid = login(A, identity["password"])
        b, bid = login(B, identity["password"])
        context = browser.new_context(viewport={"width": 1440, "height": 960},
                                      timezone_id="Asia/Ho_Chi_Minh", locale="en-US")
        page = context.new_page()
        page.set_default_timeout(12000)
        sign_in(page, identity["password"])
        for feature in args.features:
            reset()
            evidence = Evidence(feature, args.phase)
            if feature == "HT01":
                run_ht01(evidence, page, a, b, aid, bid)
            elif feature == "HT02":
                run_ht02(evidence, page, a, aid, bid)
            else:
                run_ht03(evidence, page, a, b)
            evidence.case(feature + "-RG", lambda: regression(evidence, a, b, aid))
            evidence.case(feature + "-CREATE", lambda: create_regression(evidence, a))
            any_failed = evidence.finish({"Chromium": browser.version, "viewport": "1440 × 960",
                "timezone": "Asia/Ho_Chi_Minh", "server": BASE, "frontend": WEB}) or any_failed
        if args.integration:
            any_failed = integration_flow(CATALOG, page, a, b, aid, bid) or any_failed
        context.close()
        browser.close()
    sys.exit(int(any_failed))


if __name__ == "__main__":
    main()

