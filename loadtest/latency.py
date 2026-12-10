import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

GATEWAY = os.environ.get('GATEWAY_URL', 'http://127.0.0.1:8000')
EMAIL = os.environ['LOAD_EMAIL']
PASSWORD = os.environ['LOAD_PASSWORD']

def percentile(values, fraction):
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (index - low)

def request(path, token=None, method='GET', body=None):
    req = Request(GATEWAY + path, data=body, method=method)
    if body is not None:
        req.add_header('Content-Type', 'application/json')
    if token is not None:
        req.add_header('Authorization', f'Bearer {token}')
    started = time.perf_counter()
    try:
        with urlopen(req, timeout=30) as response:
            response.read()
            status = response.status
    except HTTPError as error:
        error.read()
        status = error.code
    except URLError:
        status = 0
    return status, (time.perf_counter() - started) * 1000

def login():
    body = json.dumps({'email': EMAIL, 'password': PASSWORD}).encode()
    status, _ = request('/auth/login', method='POST', body=body)
    if status != 200:
        raise SystemExit(f'login failed: {status}')
    req = Request(
        GATEWAY + '/auth/login',
        data=body,
        method='POST',
        headers={'Content-Type': 'application/json'},
    )
    with urlopen(req, timeout=30) as response:
        return json.loads(response.read())['access_token']

def level(name, path, token, workers, total):
    latencies = []
    errors = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(request, path, token) for _ in range(total)]
        for job in as_completed(jobs):
            status, elapsed = job.result()
            latencies.append(elapsed)
            if status < 200 or status >= 300:
                errors += 1
    print(
        f'{name:8} clients={workers:2} n={total:3} '
        f'p50={percentile(latencies, 0.50):7.0f}ms '
        f'p95={percentile(latencies, 0.95):7.0f}ms '
        f'errors={errors}/{total}'
    )

def main():
    token = login()
    print('endpoint clients  requests  p50  p95  errors')
    for workers in (1, 5, 10, 20):
        level('search', '/books/search?q=dune&limit=5', None, workers, 20)
        level('library', '/library', token, workers, 40)

if __name__ == '__main__':
    main()