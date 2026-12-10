import os
import time
from contextlib import asynccontextmanager

import anyio
import httpx
import jwt
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.db import connect

client = httpx.Client(timeout=30)

@asynccontextmanager
async def lifespan(_app):
    yield
    client.close()

app = FastAPI(title="API Gateway", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        'http://localhost:8080',
        'http://127.0.0.1:8080',
        'http://localhost:5500',
        'http://127.0.0.1:5500',
    ],
    allow_methods=['*'],
    allow_headers=['*'],
)

class UsageMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        latency_ms = int((time.perf_counter() - started) * 1000)
        record_usage(request, response.status_code, latency_ms)
        return response
app.add_middleware(UsageMiddleware)

def usage_path(path):
    return '/'.join(f'{id}' if part.isdigit() else part for part in path.split('/'))

def user_id_from_request(request):
    header = request.headers.get('authorization')
    if header is None or not header.lower().startswith('bearer '):
        return None
    token = header.split(' ', 1)[1]
    try:
        payload = jwt.decode(token, os.environ['JWT_SECRET'], algorithms=['HS256'])
        return int(payload['sub'])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None

def record_usage(request, status_code, latency_ms):
    if request.method == 'OPTIONS':
        return
    try:
        with connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    '''
                    insert into endpoint_usage (method, path, status_code, latency_ms, user_id)
                    values (%s, %s, %s, %s, %s)
                    ''',
                    (
                        request.method,
                        usage_path(request.url.path),
                        status_code,
                        latency_ms,
                        user_id_from_request(request),
                    ),
                )
    except Exception:
        return

def require_admin(request):
    header = request.headers.get('authorization')
    if header is None or not header.lower().startswith('bearer '):
        raise HTTPException(status_code=401, detail='Not authenticated')
    try:
        payload = jwt.decode(header.split(' ', 1)[1], os.environ['JWT_SECRET'], algorithms=['HS256'])
    except (jwt.PyJWTError, KeyError):
        raise HTTPException(status_code=401, detail='Not authenticated')
    if payload.get('role') != 'admin':
        raise HTTPException(status_code=403, detail='Admin only')
    return payload

@app.get("/health")
def health():
    return {"status": "ok", "service": os.environ.get("SERVICE_NAME", "gateway")}

@app.get('/admin/usage')
def usage(request: Request):
    require_admin(request)
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select method, path, count(*) as calls,
                       round(avg(latency_ms)) as avg_latency_ms,
                       max(called_at) as last_called_at
                from endpoint_usage
                group by method, path
                order by calls desc
                '''
            )
            rows = cursor.fetchall()
    for row in rows:
        if row['avg_latency_ms'] is not None:
            row['avg_latency_ms'] = int(row['avg_latency_ms'])
    return {'usage': rows}

def request_body(request: Request):
    return anyio.from_thread.run(request.body)

def proxy_response(response):
    return Response(
        content=response.content,
        status_code=response.status_code,
        media_type='application/json',
    )

@app.get('/books/{path:path}')
def books(path: str, request: Request):
    url = f'{os.environ.get('CATALOG_SERVICE_URL', 'https://localhost:8002')}/books/{path}'
    response = client.get(url, params=request.query_params)
    return proxy_response(response)

@app.api_route('/auth/{path:path}', methods=['GET', 'POST'])
def auth(path: str, request: Request):
    url = f'{os.environ.get('AUTH_SERVICE_URL', 'http://localhost:8001')}/auth/{path}'
    headers = {}
    authorization = request.headers.get('authorization')
    if authorization is not None:
        headers['authorization'] = authorization
    content_type = request.headers.get('content-type')
    if content_type is not None:
        headers['content-type'] = content_type
    response = client.request(
        request.method,
        url,
        params=request.query_params,
        content=request_body(request),
        headers=headers,
    )
    return proxy_response(response)

@app.api_route('/library', methods=['GET', 'POST'])
@app.api_route('/library/{path:path}', methods=['GET', 'POST', 'PATCH', 'DELETE'])
@app.api_route('/goals', methods=['GET', 'POST'])
@app.api_route('/stats/{path:path}', methods=['GET'])
def library(request: Request, path: str = ''):
    user_id = user_id_from_request(request)
    if user_id is None:
        return Response(
            content='{"detail":"Not authenticated"}',
            status_code=401,
            media_type='application/json',
        )
    base = os.environ.get('LIBRARY_SERVICE_URL', 'http://localhost:8003')
    url = f'{base}{request.url.path}'
    headers = {'x-user-id': str(user_id)}
    content_type = request.headers.get('content-type')
    if content_type is not None:
        headers['content-type'] = content_type
    response = client.request(
        request.method,
        url,
        params=request.query_params,
        content=request_body(request),
        headers=headers,
    )
    return proxy_response(response)
