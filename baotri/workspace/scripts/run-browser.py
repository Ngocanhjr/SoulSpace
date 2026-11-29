import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from time import monotonic, sleep
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


SCRIPTS = Path(__file__).resolve().parent
WORKSPACE = SCRIPTS.parent
EVIDENCE = WORKSPACE.parent / 'Corrective_Maintenance'
FOLDERS = {'C03': 'C03_Chon_anh', 'C02': 'C02_Chi_tiet_bai_viet', 'C01': 'C01_Danh_sach_bai_viet'}
VIEWPORT = {'width': 1440, 'height': 1000}
ACTOR = {'id': '10000000-0000-4000-8000-000000000001', 'username': 'maintenance_tester', 'avatarUrl': None}


def fixtures(page, origin, surprises, live):
    def restrict(route):
        parts = urlsplit(route.request.url)
        if not route.request.url.startswith(f'{origin}/') and parts.scheme in ('http', 'https'):
            route.abort('blockedbyclient')
        elif not live and parts.path.startswith('/api/'):
            surprises.append(f'{route.request.method} {parts.path}')
            route.abort('blockedbyclient')
        else:
            route.continue_()

    page.route('**/*', restrict)
    if live:
        return
    page.route('**/api/v1/auth/me', lambda route: route.fulfill(json={'authentication': True, 'user': ACTOR}))
    page.route('**/api/v1/auth/csrf', lambda route: route.fulfill(json={'token': 'fixture-csrf'}))
    page.route('**/api/v1/notifications*', lambda route: route.fulfill(json={
        'items': [], 'nextCursor': None, 'unreadCount': 0,
    }))


def wait_for_server(server, origin):
    expires = monotonic() + 25
    while server.poll() is None and monotonic() < expires:
        try:
            with urlopen(origin, timeout=1):
                return
        except (URLError, TimeoutError):
            sleep(0.25)
    raise RuntimeError('Vite did not start. Check the matching Vite log.')


def case_list(groups):
    for group in groups:
        if group == 'C03':
            from c03_browser import cases
        else:
            from read_browser import cases
        yield from ((test_id, run) for test_id, run in cases() if test_id.startswith(f'TC-{group}-'))


def run_case(browser, origin, phase, out, test_id, run, metadata, live):
    context = browser.new_context(viewport=VIEWPORT, locale='en-US', timezone_id='Asia/Ho_Chi_Minh')
    page = context.new_page()
    page.set_default_timeout(6500)
    page.set_default_navigation_timeout(20000)
    events = []
    surprises = []
    images = []

    def record_request(event, request, **details):
        path = urlsplit(request.url).path
        if path.startswith('/api/'):
            events.append({'event': event, 'method': request.method, 'path': path, **details})

    def capture(suffix=''):
        if suffix and not re.fullmatch(r'[a-zA-Z0-9_-]+', suffix):
            raise ValueError(f'Invalid screenshot suffix: {suffix}')
        image = f'{test_id}_{phase}' + (f'_{suffix}' if suffix else '') + '.png'
        page.screenshot(path=out / 'Screenshots' / image, animations='disabled')
        images.append(image)

    page.on('request', lambda request: record_request('request', request))
    page.on('response', lambda response: record_request('response', response.request, status=response.status))
    page.on('requestfailed', lambda request: record_request('requestfailed', request, error=request.failure))
    page.on('console', lambda msg: events.append({'event': 'console', 'level': msg.type, 'text': msg.text})
            if msg.type in ('error', 'warning') else None)
    page.on('pageerror', lambda error: events.append({'event': 'pageerror', 'text': str(error)}))
    fixtures(page, origin, surprises, live)

    started = monotonic()
    details = {}
    status = 'PASS'
    try:
        details = run(page, origin, capture) or {}
    except AssertionError as error:
        status, details = 'FAIL', {'assertion': str(error)}
    except Exception as error:
        status, details = 'BLOCKED', {'harness_error': f'{type(error).__name__}: {error}'}
    if surprises:
        status, details = 'BLOCKED', {**details, 'unexpected_api': surprises}
    if not images:
        try:
            capture()
        except Exception as error:
            details['screenshot_error'] = str(error)
            status = 'BLOCKED'
    context.close()

    result = {**metadata, 'test': test_id, 'phase': phase, 'status': status,
              'duration_seconds': round(monotonic() - started, 3), 'observed': details, 'screenshots': images}
    (out / 'Tests' / f'{test_id}_{phase}.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'Logs' / f'{test_id}_{phase}.jsonl').write_text(''.join(json.dumps(event, ensure_ascii=False) + '\n' for event in events), encoding='utf-8')
    print(f'{test_id} {status}: {json.dumps(details, ensure_ascii=False)}', flush=True)
    return status


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['Before', 'After', 'Integration'])
    parser.add_argument('groups', nargs='+', choices=list(FOLDERS))
    parser.add_argument('--port', type=int, default=4177)
    parser.add_argument('--browser', type=Path, help='Use an installed Chromium executable')
    parser.add_argument('--only', nargs='+', help='Run the selected test IDs')
    parser.add_argument('--live', type=Path, help='Ready file from the isolated backend')
    parser.add_argument('--scratch', action='store_true', help='Capture harness diagnostics in workspace only')
    args = parser.parse_args()
    phase = args.phase
    repo = WORKSPACE.parent.parent
    origin = f'http://127.0.0.1:{args.port}'
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    paths = ['frontend/src/page/PostPage/PostPage.jsx', 'frontend/src/page/PostDetailPage/PostDetailPage.jsx',
             'frontend/src/Components/ListPost/ListPost.jsx']
    snapshot = {path: subprocess.check_output(['git', 'hash-object', '--path', path, path], cwd=repo, text=True).strip()
                for path in paths}
    cases = [(test_id, run) for test_id, run in case_list(args.groups)
             if not args.only or test_id in args.only]
    server_command = ['node', str(SCRIPTS / 'serve-frontend.mjs'), str(args.port)]
    if args.live:
        from live_browser import live_cases
        ready = json.loads(args.live.read_text(encoding='utf-8-sig'))
        backend = urlsplit(ready['baseUrl'])
        if backend.scheme != 'http' or backend.hostname != '127.0.0.1' or not backend.port:
            raise ValueError('Isolated backend must be on loopback')
        server_command.append(str(backend.port))
        cases = live_cases(ready, args.live.parent, phase)
    if not cases:
        raise ValueError('No selected cases')
    run_label = f'{phase}-{args.port}' + ('-live' if args.live else '')
    environment = {**os.environ, 'TEMP': str(WORKSPACE / 'temporary'), 'TMP': str(WORKSPACE / 'temporary')}
    log_path = WORKSPACE / 'temporary' / f'vite-{run_label}.log'
    status_counts = dict.fromkeys(('PASS', 'FAIL', 'BLOCKED'), 0)

    with log_path.open('w', encoding='utf-8') as log:
        server = subprocess.Popen(server_command, cwd=repo,
                                  env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            wait_for_server(server, origin)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True, executable_path=args.browser, env=environment)
                metadata = {'git_head': commit, 'git_blob_by_path': snapshot, 'browser': f'Chromium {browser.version}',
                            'viewport': VIEWPORT, 'mode': (
                                'isolated Spring Boot and PostgreSQL; mocked cloud storage, test database queue fixture, selected browser faults'
                                if args.live else 'controlled HTTP with real Vite frontend')}
                for test_id, run in cases:
                    group = test_id.split('-')[1]
                    if args.scratch:
                        out = WORKSPACE / 'temporary' / f'browser-{run_label}' / group
                    elif phase == 'Integration':
                        out = EVIDENCE / 'Integration' / 'Browser' / group
                    else:
                        out = EVIDENCE / FOLDERS[group] / phase
                    for folder in ('Screenshots', 'Tests', 'Logs'):
                        (out / folder).mkdir(parents=True, exist_ok=True)
                    if (out / 'Tests' / f'{test_id}_{phase}.json').exists() and not args.scratch:
                        raise FileExistsError(f'Preserving existing evidence for {test_id} ({phase})')
                    status_counts[run_case(browser, origin, phase, out, test_id, run, metadata, bool(args.live))] += 1
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print(f'{phase} {commit}: {status_counts}', flush=True)
    return 1 if status_counts['FAIL'] or status_counts['BLOCKED'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
