from hashlib import sha256
from uuid import UUID

from playwright.sync_api import expect

from c03_browser import IMAGES, assert_images, displayed_widths, multipart_parts, open_composer, select_images
from read_browser import FEED_PATH, expect_failed_get, expect_http_get


def sign_in(page, base_url, actor):
    page.goto(base_url + '/#/signin', wait_until='domcontentloaded')
    page.get_by_placeholder('Username').fill(actor['username'])
    page.get_by_placeholder('Password').fill(actor['password'])
    page.get_by_role('button', name='Sign In', exact=True).click()
    expect(page).to_have_url(base_url + '/#/')
    expect(page.get_by_text('Corrective HTTP probe C03', exact=True)).to_be_visible()


def create_and_reload(page, base_url, phase, capture):
    content = f'TC-C03-05-LIVE - {phase}'
    open_composer(page, base_url)
    page.get_by_placeholder('Start a new post...').fill(content)
    select_images(page, IMAGES[:1])
    select_images(page, IMAGES[1:2])
    draft = displayed_widths(page)
    capture('draft')

    with page.expect_response(lambda response: response.url == base_url + '/api/v1/blogs'
                              and response.request.method == 'POST') as submission:
        page.get_by_role('button', name='Post', exact=True).click()
    response = submission.value
    assert response.ok, f'Spring Boot POST /api/v1/blogs returned HTTP {response.status}'
    names = [name for field, name, _ in multipart_parts(response.request) if field == 'files']
    created = response.json()
    post_id = str(UUID(created['blogId']))
    assert not created['failedFiles'], f'Spring reported failed files: {created["failedFiles"]}'
    expect(page).to_have_url(base_url + '/#/')
    expect(page.get_by_text(content, exact=True)).to_be_visible()

    path = f'/api/v1/blogs/{post_id}'
    url = base_url + f'/#/post/{post_id}'
    detail = expect_http_get(page, path, 200, lambda: page.goto(url)).json()
    assert detail['id'] == post_id and detail['content'] == content, 'Reopened detail differs from created post'
    expect(page.get_by_text(content, exact=True)).to_be_visible()
    expect(page.locator('img[alt^="Post image"]').first).to_be_visible()
    reloaded = displayed_widths(page, 'img[alt^="Post image"]')
    capture('reloaded')

    hashes = []
    for image_path in detail['imageContentUrls']:
        assert image_path.startswith('/api/v1/media/'), f'Unexpected synthetic media path: {image_path}'
        image = page.request.get(base_url + image_path)
        assert image.ok, f'Media GET returned HTTP {image.status}'
        hashes.append(sha256(image.body()).hexdigest())
    expected = [sha256(image['buffer']).hexdigest() for image in IMAGES[:2]]
    observed = {'post_id': post_id, 'http_status': response.status, 'multipart_names': names,
                'draft_widths': draft, 'reloaded_widths': reloaded, 'reloaded_count': len(hashes),
                'media_sha256': hashes}
    assert names == ['A.png', 'B.png'] and hashes == expected, f'Expected multipart and reloaded media A then B: {observed}'
    assert_images(draft, [112, 122])
    assert_images(reloaded, [112, 122])
    return observed, content


def retry_against_backend(page, base_url, post_id, content, capture):
    feed_url = base_url + '/#/'
    pattern = base_url + FEED_PATH
    bad_feed = lambda route: route.fulfill(status=200, json={'posts': []})
    page.route(pattern, bad_feed, times=1)
    expect_http_get(page, FEED_PATH, 200, lambda: page.goto(feed_url))
    expect(page.get_by_role('alert').filter(has_text='Unable to load posts.')).to_be_visible()
    capture('C01_feed_error')
    retry = page.get_by_role('button', name='Try again', exact=True)
    feed = expect_http_get(page, FEED_PATH, 200, retry.click).json()
    assert any(post['id'] == post_id for post in feed), 'Real feed did not contain the created post on retry'
    expect(page.get_by_text(content, exact=True)).to_be_visible()
    capture('C01_feed_retry')

    path = f'/api/v1/blogs/{post_id}'
    abort_once = lambda route: route.abort('internetdisconnected')
    page.route(base_url + path, abort_once, times=1)
    failure = expect_failed_get(page, path, lambda: page.goto(base_url + f'/#/post/{post_id}'))
    expect(page.get_by_role('alert').filter(has_text='Unable to load post details.')).to_be_visible()
    capture('C02_detail_error')
    detail = expect_http_get(page, path, 200, retry.click).json()
    assert detail['id'] == post_id, 'Real detail did not load the created post on retry'
    expect(page.get_by_text(content, exact=True)).to_be_visible()
    capture('C02_detail_retry')

    absent = '00000000-0000-4000-8000-000000000003'
    missing = expect_http_get(page, f'/api/v1/blogs/{absent}', 404,
                              lambda: page.goto(base_url + f'/#/post/{absent}'))
    expect(page.get_by_text('Post not found.', exact=True)).to_be_visible()
    expect(retry).to_have_count(0)
    capture('C02_real_404')
    return {'C01': {'injected_payload': {'posts': []}, 'real_retry_status': 200},
            'C02': {'injected_failure': failure, 'real_retry_status': 200, 'real_missing_status': missing.status}}


def live_cases(ready, marker_folder, phase):
    def run(page, base_url, capture):
        sign_in(page, base_url, ready)
        observed, content = create_and_reload(page, base_url, phase, capture)
        if phase == 'Integration':
            observed.update(retry_against_backend(page, base_url, observed['post_id'], content, capture))
            (marker_folder / 'stop').write_text(observed['post_id'], encoding='ascii')
        return observed

    return [('TC-C03-05-LIVE', run)]
