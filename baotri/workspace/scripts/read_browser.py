"""Controlled browser cases for C02 and C01 using the real SoulSpace UI."""

import re
from urllib.parse import urlsplit

from playwright.sync_api import expect


POST_ID = "10000000-0000-4000-8000-000000000001"
SECOND_POST_ID = "10000000-0000-4000-8000-000000000002"
AUTHOR_ID = "20000000-0000-4000-8000-000000000001"
DETAIL_PATH = f"/api/v1/blogs/{POST_ID}"
DETAIL_ROUTE = f"/#/post/{POST_ID}"
FEED_PATH = "/api/v1/soulspaces"
AUTHOR_POSTS_PATH = f"/api/v1/blogs/{AUTHOR_ID}/blogs"
DETAIL_LOAD_ERROR = "Unable to load post details."
FEED_LOAD_ERROR = "Unable to load posts."
POST_NOT_FOUND = "Post not found."
EMPTY_FEED = "Empty post"
FIRST_CONTENT = "Bài viết đối chứng số một"
SECOND_CONTENT = "Bài viết đối chứng số hai"
UI_TIMEOUT_MS = 5_000


def blog(post_id, content):
    return {
        "id": post_id,
        "userId": AUTHOR_ID,
        "username": "fixture_author",
        "userAvatarUrl": None,
        "content": content,
        "imageContentUrls": [],
        "likesCount": 2,
        "commentsCount": 0,
        "sharesCount": 0,
        "sharedByMe": False,
        "likedUserIds": [],
        "published": True,
        "createdAt": "2026-11-26T09:00:00Z",
        "updatedAt": "2026-11-26T09:00:00Z",
    }


POST = blog(POST_ID, FIRST_CONTENT)
FEED = [POST, blog(SECOND_POST_ID, SECOND_CONTENT)]
BAD_FEED = {"posts": []}
MISSING_POST = {"code": "BLOG_NOT_FOUND", "message": "Blog not found"}
SERVER_ERROR = {"code": "INTERNAL_ERROR", "message": "Controlled server error"}


def route_pattern(path):
    return re.compile(re.escape(path) + r"$")


def matches_request(request, path):
    return request.method == "GET" and urlsplit(request.url).path == path


def route_response(page, path, current_result):
    def handle(route):
        status, payload = current_result()
        if status is None:
            route.abort("internetdisconnected")
        else:
            route.fulfill(status=status, json=payload)

    page.route(route_pattern(path), handle)


def expect_http_get(page, path, status, action):
    with page.expect_response(
        lambda response: matches_request(response.request, path), timeout=UI_TIMEOUT_MS
    ) as pending:
        action()
    response = pending.value
    assert response.status == status, f"GET {path}: expected HTTP {status}, got {response.status}"
    return response


def expect_failed_get(page, path, action):
    with page.expect_event(
        "requestfailed",
        predicate=lambda request: matches_request(request, path)
        and "INTERNET_DISCONNECTED" in (request.failure or ""),
        timeout=UI_TIMEOUT_MS,
    ) as pending:
        action()
    return pending.value.failure


def detail_elements(page):
    return (
        page.get_by_text(POST_NOT_FOUND, exact=True),
        page.get_by_role("alert").filter(has_text=DETAIL_LOAD_ERROR),
        page.get_by_text(FIRST_CONTENT, exact=True),
    )


def feed_elements(page):
    return (
        page.get_by_text(EMPTY_FEED, exact=True),
        page.get_by_role("alert").filter(has_text=FEED_LOAD_ERROR),
        page.get_by_text(FIRST_CONTENT, exact=True),
    )


def wait_for_terminal_state(elements, alternative=None):
    first, second, third = elements
    terminal = first.or_(second).or_(third)
    if alternative is not None:
        terminal = terminal.or_(alternative)
    expect(terminal.first).to_be_visible(timeout=UI_TIMEOUT_MS)


def retry_button(page):
    return page.get_by_role("button", name="Try again", exact=True)


def assert_load_error(page, elements, error_text):
    empty_or_missing, error, content = elements
    visible_state = {
        "empty_or_not_found": empty_or_missing.is_visible(),
        "load_error": error.is_visible(),
        "retry": retry_button(page).is_visible(),
        "post_content": content.is_visible(),
    }
    assert visible_state == {
        "empty_or_not_found": False,
        "load_error": True,
        "retry": True,
        "post_content": False,
    }, f"Expected persistent '{error_text}' with Try again, observed {visible_state}"


def detail_404(page, base_url, capture):
    route_response(page, DETAIL_PATH, lambda: (404, MISSING_POST))
    expect_http_get(page, DETAIL_PATH, 404, lambda: page.goto(base_url + DETAIL_ROUTE))
    elements = detail_elements(page)
    wait_for_terminal_state(elements)
    capture()
    missing, error, content = elements
    assert missing.is_visible(), "HTTP 404 should display 'Post not found.'"
    assert not error.is_visible() and not content.is_visible(), "HTTP 404 displayed another state"
    assert not retry_button(page).is_visible(), "HTTP 404 should have no temporary-error retry"
    return {"status": 404, "state": POST_NOT_FOUND}


def detail_failure(page, base_url, capture, status, recover=False):
    result = (status, SERVER_ERROR)
    route_response(page, DETAIL_PATH, lambda: result)
    open_detail = lambda: page.goto(base_url + DETAIL_ROUTE)
    observed_failure = (
        expect_failed_get(page, DETAIL_PATH, open_detail)
        if status is None
        else expect_http_get(page, DETAIL_PATH, status, open_detail).status
    )
    elements = detail_elements(page)
    wait_for_terminal_state(elements)
    if recover:
        capture("failure")
    else:
        capture()
    assert_load_error(page, elements, DETAIL_LOAD_ERROR)
    observed = {"failure": observed_failure, "state": DETAIL_LOAD_ERROR, "retry": True}
    if recover:
        result = (200, POST)
        expect_http_get(page, DETAIL_PATH, 200, lambda: retry_button(page).click())
        expect(elements[2]).to_be_visible(timeout=UI_TIMEOUT_MS)
        assert not elements[1].is_visible(), "Recovered detail still displayed an error"
        capture("recovered")
        observed["recovered"] = {"status": 200, "content": FIRST_CONTENT}
    return observed


def detail_offline(page, base_url, capture):
    return detail_failure(page, base_url, capture, None)


def detail_http_500(page, base_url, capture):
    return detail_failure(page, base_url, capture, 500)


def detail_retry(page, base_url, capture):
    return detail_failure(page, base_url, capture, None, recover=True)


def detail_success(page, base_url, capture, detail_route=DETAIL_ROUTE):
    route_response(page, DETAIL_PATH, lambda: (200, POST))
    expect_http_get(page, DETAIL_PATH, 200, lambda: page.goto(base_url + detail_route))
    elements = detail_elements(page)
    wait_for_terminal_state(elements)
    capture()
    missing, error, content = elements
    assert content.is_visible(), f"HTTP 200 should display post content: {FIRST_CONTENT}"
    expect(page.get_by_text("@fixture_author", exact=True)).to_be_visible(timeout=UI_TIMEOUT_MS)
    assert not missing.is_visible() and not error.is_visible(), "Successful detail displayed an error"
    return {"status": 200, "content": FIRST_CONTENT, "author": "fixture_author"}


def search_detail_success(page, base_url, capture):
    return detail_success(page, base_url, capture, f"/#/search/post/{POST_ID}")

#Tái hiện lỗi
def feed_failure(page, base_url, capture, payload, recover=False, malformed_row=False):
    current_payload = payload
    route_response(page, FEED_PATH, lambda: (200, current_payload))
    expect_http_get(page, FEED_PATH, 200, lambda: page.goto(base_url + "/#/"))
    elements = feed_elements(page)
    alternative = page.get_by_text("Unknown user", exact=True) if malformed_row else None
    wait_for_terminal_state(elements, alternative)
    if recover:
        capture("failure")
    else:
        capture()
    assert_load_error(page, elements, FEED_LOAD_ERROR)
    observed = {"status": 200, "payload": payload, "state": FEED_LOAD_ERROR, "retry": True}
    if recover:
        current_payload = FEED
        expect_http_get(page, FEED_PATH, 200, lambda: retry_button(page).click())
        expect(elements[2]).to_be_visible(timeout=UI_TIMEOUT_MS)
        expect(page.get_by_text(SECOND_CONTENT, exact=True)).to_be_visible(timeout=UI_TIMEOUT_MS)
        assert not elements[1].is_visible(), "Recovered feed still displayed an error"
        capture("recovered")
        observed["recovered"] = {"status": 200, "post_count": len(FEED)}
    return observed


def feed_malformed(page, base_url, capture):
    return feed_failure(page, base_url, capture, BAD_FEED)


def feed_empty(page, base_url, capture):
    route_response(page, FEED_PATH, lambda: (200, []))
    expect_http_get(page, FEED_PATH, 200, lambda: page.goto(base_url + "/#/"))
    elements = feed_elements(page)
    wait_for_terminal_state(elements)
    capture()
    empty, error, content = elements
    assert empty.is_visible(), "HTTP 200 with [] should display 'Empty post'"
    assert not error.is_visible() and not content.is_visible(), "Empty feed displayed another state"
    assert not retry_button(page).is_visible(), "Empty feed should have no error retry"
    return {"status": 200, "payload": [], "state": EMPTY_FEED}


def feed_success(page, base_url, capture):
    route_response(page, FEED_PATH, lambda: (200, FEED))
    expect_http_get(page, FEED_PATH, 200, lambda: page.goto(base_url + "/#/"))
    elements = feed_elements(page)
    wait_for_terminal_state(elements)
    capture()
    empty, error, first = elements
    assert first.is_visible(), f"Valid list should show first content: {FIRST_CONTENT}"
    expect(page.get_by_text(SECOND_CONTENT, exact=True)).to_be_visible(timeout=UI_TIMEOUT_MS)
    assert not empty.is_visible() and not error.is_visible(), "Valid feed displayed another state"
    return {"status": 200, "post_count": len(FEED), "contents": [FIRST_CONTENT, SECOND_CONTENT]}


def feed_retry(page, base_url, capture):
    return feed_failure(page, base_url, capture, BAD_FEED, recover=True)


def feed_malformed_row(page, base_url, capture):
    return feed_failure(page, base_url, capture, [{}], malformed_row=True)


def public_profile_success(page, base_url, capture):
    route_response(
        page,
        f"/api/v1/users/{AUTHOR_ID}",
        lambda: (
            200,
            {"id": AUTHOR_ID, "username": "fixture_author", "fullname": "Tác giả đối chứng"},
        ),
    )
    route_response(page, AUTHOR_POSTS_PATH, lambda: (200, [POST]))
    expect_http_get(
        page, AUTHOR_POSTS_PATH, 200, lambda: page.goto(base_url + f"/#/user/{AUTHOR_ID}")
    )
    elements = feed_elements(page)
    wait_for_terminal_state(elements)
    capture()
    empty, error, content = elements
    assert content.is_visible(), f"Public profile should show its post: {FIRST_CONTENT}"
    expect(page.get_by_text("1 public post", exact=True)).to_be_visible(timeout=UI_TIMEOUT_MS)
    assert not empty.is_visible() and not error.is_visible(), "Public profile list displayed another state"
    return {"status": 200, "post_count": 1, "content": FIRST_CONTENT}


def cases():
    return [
        ("TC-C02-01", detail_404),
        ("TC-C02-02", detail_offline),
        ("TC-C02-03", detail_http_500),
        ("TC-C02-04", detail_retry),
        ("TC-C02-05", detail_success),
        ("TC-C02-06", search_detail_success),
        ("TC-C01-01", feed_malformed),
        ("TC-C01-02", feed_empty),
        ("TC-C01-03", feed_success),
        ("TC-C01-04", feed_retry),
        ("TC-C01-05", feed_malformed_row),
        ("TC-C01-06", public_profile_success),
    ]
