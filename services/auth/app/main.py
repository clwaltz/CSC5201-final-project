import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from pymysql.err import IntegrityError

from app.db import connect

app = FastAPI(title='Auth Service')
bearer = HTTPBearer(auto_error=False)

class Register(BaseModel):
    email: str
    password: str
    display_name: str

class Login(BaseModel):
    email: str
    password: str

def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def token_for(user):
    payload = {
        'sub': str(user['id']),
        'role': user['role'],
        'exp': datetime.now(timezone.utc) + timedelta(hours=24)
    }
    return jwt.encode(payload, os.environ['JWT_SECRET'], algorithm='HS256')

def user_from_token(token):
    try:
        payload = jwt.decode(token, os.environ['JWT_SECRET'], algorithms=['HS256'])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail='Not authenticated')
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                'select id, email, display_name, role from users where id = %s',
                (payload['sub'],),
            )
            user = cursor.fetchone()
    if user is None:
        raise HTTPException(status_code=401, detail='Not authenticated')
    return user

@app.get('/health')
def health():
    return {'status': 'ok', 'service': os.environ.get('SERVICE_NAME', 'auth')}

@app.post('/auth/register', status_code=201)
def register(body: Register):
    try:
        with connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    '''
                    insert into users (email, password_hash, display_name)
                    values (%s, %s, %s)
                    ''',
                    (body.email, hash_password(body.password), body.display_name)
                )
                user_id = cursor.lastrowid
    except IntegrityError:
        raise HTTPException(status_code=409, detail='Email already registered')
    return {'id': user_id, 'email': body.email, 'display_name': body.display_name}

@app.post('/auth/login')
def login(body: Login):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                'select id, email, password_hash, display_name, role from users where email = %s',
                (body.email,)
            )
            user = cursor.fetchone()
    password_ok = (
        user is not None
        and bcrypt.checkpw(body.password.encode(), user['password_hash'].encode())
    )
    if not password_ok:
        raise HTTPException(status_code=401, detail='Invalid email or password')
    return {'access_token': token_for(user)}

@app.get('/auth/me')
def me(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise HTTPException(status_code=401, detail='Not authenticated')
    return user_from_token(credentials.credentials)
