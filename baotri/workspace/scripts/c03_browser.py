import struct
import zlib
from email import policy
from email.parser import BytesParser

from playwright.sync_api import expect


ERROR_MESSAGE = "Choose up to 10 JPEG/PNG images, each no larger than 10 MiB."
COLORS = (
    (35, 107, 184), (210, 73, 69), (50, 147, 81), (157, 83, 174),
    (215, 150, 42), (31, 148, 157), (153, 94, 61), (223, 98, 149),
    (70, 99, 151), (110, 135, 54), (122, 87, 112),
)
POST_ID = "c0300000-0000-4000-8000-000000000005"
USER_ID = "c0300000-0000-4000-8000-000000000001"
POST_CONTENT = "TC-C03-05 - Bai viet kiem thu hai anh"


def png_chunk(kind, data):
    return (
        struct.pack(">I", len(data)) + kind + data
        + struct.pack(">I", zlib.crc32(kind + data))
    )


def make_image(index, color):
    width = 112 + 10 * index
    height = 76
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = (b"\0" + bytes(color) * width) * height
    content = (
        b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(pixels)) + png_chunk(b"IEND", b"")
    )
    return {"name": f"{chr(65 + index)}.png", "mimeType": "image/png", "buffer": content}


IMAGES = tuple(make_image(index, color) for index, color in enumerate(COLORS))


def open_composer(page, base_url):
    page.goto(base_url + "/#/post")
    expect(page.get_by_text("Make your new post", exact=True)).to_be_visible()


def select_images(page, images):
    page.locator("#fileInput").set_input_files(list(images))
    # Allow the effect that updates blob URLs to run after the file input event.
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")


def displayed_widths(page, selector='img[alt^="preview-"]'):
    return page.locator(selector).evaluate_all(
        """(images) => Promise.all(images.map(async (image) => {
            await image.decode().catch(() => {});
            return image.naturalWidth;
        }))"""
    )


def assert_images(actual, expected):
    assert actual == expected, f"Expected image widths in order {expected}; got {actual}"


def test_keep_first_image(page, base_url, capture):
    open_composer(page, base_url)
    select_images(page, IMAGES[:1])
    assert_images(displayed_widths(page), [112])
    select_images(page, IMAGES[1:2])
    widths = displayed_widths(page)
    capture()
    assert_images(widths, [112, 122])
    return {"selections": [["A.png"], ["B.png"]], "preview_widths": widths}


def test_accept_ten(page, base_url, capture):
    open_composer(page, base_url)
    select_images(page, IMAGES[:5])
    select_images(page, IMAGES[5:10])
    widths = displayed_widths(page)
    error_visible = page.get_by_text(ERROR_MESSAGE, exact=True).is_visible()
    capture()
    assert_images(widths, list(range(112, 203, 10)))
    assert not error_visible, "A cumulative total of exactly 10 triggered the limit error"
    return {"batch_sizes": [5, 5], "preview_widths": widths, "error_visible": error_visible}


def test_reject_eleven(page, base_url, capture):
    open_composer(page, base_url)
    select_images(page, IMAGES[:8])
    select_images(page, IMAGES[8:11])
    widths = displayed_widths(page)
    error_visible = page.get_by_text(ERROR_MESSAGE, exact=True).is_visible()
    capture()
    expected = list(range(112, 183, 10))
    assert error_visible and widths == expected, (
        f"Expected limit error and retained widths {expected}; got "
        f"error_visible={error_visible}, widths={widths}"
    )
    return {"batch_sizes": [8, 3], "preview_widths": widths, "error_visible": error_visible}


def test_reject_invalid_batch(page, base_url, capture):
    open_composer(page, base_url)
    select_images(page, IMAGES[:1])
    invalid = {"name": "invalid.txt", "mimeType": "text/plain", "buffer": b"C03 fixture"}
    select_images(page, [IMAGES[1], invalid])
    widths = displayed_widths(page)
    error_visible = page.get_by_text(ERROR_MESSAGE, exact=True).is_visible()
    capture()
    assert error_visible and widths == [112], (
        "Expected validation error and only the earlier A.png preview; got "
        f"error_visible={error_visible}, widths={widths}"
    )
    return {"rejected_batch": ["B.png", "invalid.txt"], "preview_widths": widths, "error_visible": error_visible}


def multipart_parts(request):
    header = f"Content-Type: {request.headers['content-type']}\r\nMIME-Version: 1.0\r\n\r\n"
    message = BytesParser(policy=policy.default).parsebytes(header.encode() + request.post_data_buffer)
    return [
        (part.get_param("name", header="content-disposition"), part.get_filename(), part.get_payload(decode=True))
        for part in message.iter_parts()
    ]


def test_publish_images(page, base_url, capture):
    uploads = []
    posts = []
    fixtures = {image["name"]: image["buffer"] for image in IMAGES}

    def create_post(route):
        parts = multipart_parts(route.request)
        files = [(filename, content) for field, filename, content in parts if field == "files"]
        fields = {field: content.decode() for field, filename, content in parts if filename is None}
        paths = [f"/c03-fixtures/{filename}" for filename, _ in files]
        uploads.append((fields, files))
        posts.append({
            "id": POST_ID,
            "userId": USER_ID,
            "username": "baotri-c03",
            "userAvatarUrl": paths[0] if paths else None,
            "content": fields.get("content"),
            "imageContentUrls": paths,
            "likesCount": 0,
            "commentsCount": 0,
            "sharesCount": 0,
            "sharedByMe": False,
            "likedUserIds": [],
            "published": fields.get("published") == "true",
            "createdAt": "2026-01-01T12:00:00Z",
            "updatedAt": "2026-01-01T12:00:00Z",
        })
        route.fulfill(status=200, json={"blogId": POST_ID, "successUrls": paths, "failedFiles": []})

    def serve_fixture_image(route):
        name = route.request.url.rsplit("/", 1)[1]
        route.fulfill(status=200, content_type="image/png", body=fixtures[name])

    page.route(base_url + "/api/v1/auth/csrf", lambda route: route.fulfill(json={"token": "c03-test-token"}))
    page.route(base_url + "/api/v1/blogs", create_post)
    page.route(base_url + "/api/v1/soulspaces", lambda route: route.fulfill(json=posts))
    page.route(base_url + "/c03-fixtures/*", serve_fixture_image)

    open_composer(page, base_url)
    page.get_by_placeholder("Start a new post...").fill(POST_CONTENT)
    select_images(page, IMAGES[:1])
    select_images(page, IMAGES[1:2])
    draft_widths = displayed_widths(page)
    capture("draft")
    page.get_by_role("button", name="Post", exact=True).click()
    expect(page).to_have_url(base_url + "/#/")
    expect(page.get_by_text(POST_CONTENT, exact=True)).to_be_visible()
    expect(page.locator('img[alt^="Post image "]').first).to_be_visible()
    feed_widths = displayed_widths(page, 'img[alt^="Post image "]')
    capture("feed")

    assert len(uploads) == 1, f"Expected exactly one create POST; got {len(uploads)}"
    fields, files = uploads[0]
    actual_names = [filename for filename, _ in files]
    assert fields == {"content": POST_CONTENT, "published": "true"}, f"Unexpected POST fields: {fields}"
    assert actual_names == ["A.png", "B.png"] and draft_widths == feed_widths == [112, 122], (
        f"Expected multipart A.png/B.png and preview/feed widths [112, 122]; got "
        f"files={actual_names}, draft_widths={draft_widths}, feed_widths={feed_widths}"
    )
    assert all(content == fixtures[filename] for filename, content in files), "Multipart changed fixture image bytes"
    return {
        "http_mode": "controlled HTTP fixture; actual browser multipart inspected; no database persistence assertion",
        "multipart_fields": fields,
        "multipart_file_names": actual_names,
        "draft_widths": draft_widths,
        "feed_widths": feed_widths,
    }


def test_remove_and_reselect(page, base_url, capture):
    open_composer(page, base_url)
    select_images(page, IMAGES[:2])
    page.get_by_role("button", name="✕", exact=True).first.click()
    expect(page.locator('img[alt^="preview-"]')).to_have_count(1)
    removed_widths = displayed_widths(page)
    assert_images(removed_widths, [122])
    select_images(page, IMAGES[:1])
    widths = displayed_widths(page)
    capture()
    assert_images(widths, [122, 112])
    return {"after_remove_widths": removed_widths, "after_reselect_widths": widths}


def cases():
    return [
        ("TC-C03-01", test_keep_first_image),
        ("TC-C03-02", test_accept_ten),
        ("TC-C03-03", test_reject_eleven),
        ("TC-C03-04", test_reject_invalid_batch),
        ("TC-C03-05", test_publish_images),
        ("TC-C03-06", test_remove_and_reselect),
    ]
