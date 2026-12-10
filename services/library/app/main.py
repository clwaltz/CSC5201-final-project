import os
import json
import calendar
from datetime import date
from decimal import Decimal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from pydantic import BaseModel
from pymysql.err import IntegrityError

from app.db import connect

app = FastAPI(title='Library Service')
STATUSES = {'want_to_read', 'reading', 'finished'}
STATUS_LABELS = {
    'want_to_read': 'Want to read',
    'reading': 'Reading',
    'finished': 'Finished',
}
class NewEntry(BaseModel):
    book_id: int
    status: str = 'want_to_read'

class EntryUpdate(BaseModel):
    status: str | None = None
    started_at: date | None = None
    finished_year: int | None = None
    finished_month: int | None = None
    finished_day: int | None = None
    rating: float | None = None

class Goal(BaseModel):
    year: int
    target_books: int

class Review(BaseModel):
    rating: float
    body: str | None = None

def current_user_id(x_user_id: int | None = Header(default=None)):
    if x_user_id is None:
        raise HTTPException(status_code=401, detail='Not authenticated')
    return x_user_id

@app.get('/health')
def health():
    return {'status': 'ok', 'service': os.environ.get('SERVICE_NAME', 'library')}

@app.get('/library')
def list_library(user_id: int = Depends(current_user_id)):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select e.book_id, e.status, e.started_at,
                e.finished_year, e.finished_month, e.finished_day,
                b.title, b.authors, b.cover_url, r.rating
                from library_entries e
                join books b on b.id = e.book_id
                left join reviews r on r.user_id = e.user_id and r.book_id = e.book_id
                where e.user_id = %s
                order by e.updated_at desc
                ''',
                (user_id,)
            )
            return {'entries': cursor.fetchall()}

@app.post('/library', status_code=201)
def add_book(body: NewEntry, user_id: int = Depends(current_user_id)):
    if body.status not in STATUSES:
        raise HTTPException(status_code=422, detail='Invalid status')
    try:
        with connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    '''
                    insert into library_entries (user_id, book_id, status)
                    values (%s, %s, %s)
                    ''',
                    (user_id, body.book_id, body.status)
                )
    except IntegrityError:
        raise HTTPException(status_code=409, detail='Book is missing or already in the library')
    return {'book_id': body.book_id, 'status': body.status}

@app.delete('/library/{book_id}', status_code=204)
def remove_book(book_id: int, user_id: int = Depends(current_user_id)):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                'delete from library_entries where user_id = %s and book_id = %s',
                (user_id, book_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail='Book is not in the library')
            cursor.execute(
                'delete from reviews where user_id = %s and book_id = %s',
                (user_id, book_id),
            )
    return Response(status_code=204)

def checked_rating(value):
    rating = Decimal(str(value))
    if rating < 0 or rating > 5 or (rating * 4) % 1 != 0:
        raise HTTPException(status_code=422, detail='Rating must be from 0 to 5, in quarter increments')
    return rating

def checked_finished_parts(year, month, day):
    if year is not None and not 1 <= year <= 9999:
        raise HTTPException(status_code=422, detail='Year must be from 1 to 9999')
    if month is not None and not 1 <= month <= 12:
        raise HTTPException(status_code=422, detail='Month must be from 1 to 12')
    if day is not None:
        if month is None:
            if not 1 <= day <= 31:
                raise HTTPException(status_code=422, detail='Day must be from 1 to 31')
        else:
            last = calendar.monthrange(year if year is not None else 2024, month)[1]
            if not 1 <= day <= last:
                raise HTTPException(status_code=422, detail='That day is not in that month')
    return year, month, day

def require_library_entry(cursor, user_id, book_id):
    cursor.execute(
        'select 1 from library_entries where user_id = %s and book_id = %s',
        (user_id, book_id),
    )
    if cursor.fetchone() is None:
        raise HTTPException(status_code=404, detail='Book is not in the library')

@app.patch('/library/{book_id}')
def update_book(book_id: int, body: EntryUpdate, user_id: int = Depends(current_user_id)):
    if body.status is not None and body.status not in STATUSES:
        raise HTTPException(status_code=422, detail='Invalid status')
    fields = body.model_dump(exclude_unset=True)
    rating_sent = 'rating' in fields
    rating = fields.pop('rating', None)
    status = fields.pop('status', None)
    date_names = ('finished_year', 'finished_month', 'finished_day')
    date_sent = any(name in fields for name in date_names)
    finished_year = fields.pop('finished_year', None)
    finished_month = fields.pop('finished_month', None)
    finished_day = fields.pop('finished_day', None)
    if rating_sent and rating is not None:
        rating = checked_rating(rating)
    if date_sent and (status is None or status == 'finished'):
        finished_year, _, _ = checked_finished_parts(finished_year, None, None)
        finished_month = None
        finished_day = None
    if status is None and not fields and not rating_sent and not date_sent:
        raise HTTPException(status_code=422, detail='No fields to update')
    with connect() as connection:
        with connection.cursor() as cursor:
            if status is not None and 'started_at' not in fields:
                cursor.execute(
                    '''
                    update library_entries
                    set status = %s,
                        started_at = case
                            when %s = 'reading' then coalesce(started_at, current_date)
                            when %s = 'want_to_read' then null
                            else started_at
                        end
                    where user_id = %s and book_id = %s
                    ''',
                    (status, status, status, user_id, book_id),
                )
            elif status is not None:
                fields['status'] = status
            if status is not None and status != 'finished':
                cursor.execute(
                    '''
                    update library_entries
                    set finished_year = null, finished_month = null, finished_day = null
                    where user_id = %s and book_id = %s
                    ''',
                    (user_id, book_id),
                )
            elif date_sent:
                cursor.execute(
                    '''
                    update library_entries
                    set finished_year = %s, finished_month = %s, finished_day = %s
                    where user_id = %s and book_id = %s
                    ''',
                    (finished_year, finished_month, finished_day, user_id, book_id),
                )
            if fields:
                assignments = ', '.join(f'{name} = %s' for name in fields)
                cursor.execute(
                    f'''
                    update library_entries
                    set {assignments}
                    where user_id = %s and book_id = %s
                    ''',
                    (*fields.values(), user_id, book_id)
                )
            require_library_entry(cursor, user_id, book_id)
            if rating_sent:
                if rating is None:
                    cursor.execute(
                        'delete from reviews where user_id = %s and book_id = %s',
                        (user_id, book_id),
                    )
                else:
                    cursor.execute(
                        '''
                        insert into reviews (user_id, book_id, rating)
                        values (%s, %s, %s) as new
                        on duplicate key update rating = new.rating
                        ''',
                        (user_id, book_id, rating),
                    )
    response = {'book_id': book_id, **fields}
    if status is not None:
        response['status'] = status
    if status is not None and status != 'finished':
        response['finished_year'] = None
        response['finished_month'] = None
        response['finished_day'] = None
    elif date_sent:
        response['finished_year'] = finished_year
        response['finished_month'] = finished_month
        response['finished_day'] = finished_day
    if rating_sent:
        response['rating'] = None if rating is None else float(rating)
    return response

@app.post('/goals', status_code=201)
def set_goal(body: Goal, user_id: int = Depends(current_user_id)):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                insert into goals (user_id, year, target_books)
                values (%s, %s, %s) as new
                on duplicate key update target_books = new.target_books
                ''',
                (user_id, body.year, body.target_books)
            )
    return {'year': body.year, 'target_books': body.target_books}

@app.get('/goals')
def list_goals(user_id: int = Depends(current_user_id)):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select year, target_books
                from goals
                where user_id = %s
                order by year desc
                ''',
                (user_id,)
            )
            return {'goals': cursor.fetchall()}

@app.post('/library/{book_id}/reviews', status_code=201)
def set_review(book_id: int, review: Review, user_id: int = Depends(current_user_id)):
    rating = checked_rating(review.rating)
    try:
        with connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    '''
                    insert into reviews (user_id, book_id, rating, body)
                    values (%s, %s, %s, %s) as new
                    on duplicate key update 
                    rating = new.rating, body = new.body
                    ''',
                    (user_id, book_id, rating, review.body)
                )
    except IntegrityError:
        raise HTTPException(status_code=409, detail='Book is missing')
    return {'book_id': book_id, 'rating': review.rating, 'body': review.body}

@app.get('/library/{book_id}/reviews')
def get_review(book_id: int, user_id: int = Depends(current_user_id)):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select rating, body, created_at
                from reviews
                where user_id = %s and book_id = %s
                ''',
                (user_id, book_id)
            )
            review = cursor.fetchone()
    if review is None:
        raise HTTPException(status_code=404, detail='Review not found')
    return review

def json_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return []
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]

def blank_cell(label):
    return {'label': label, 'count': 0, 'rating_sum': Decimal(0), 'rating_n': 0}

def touch(bucket, key, label, rating):
    cell = bucket.get(key)
    if cell is None:
        cell = blank_cell(label)
        bucket[key] = cell
    cell['count'] += 1
    if rating is not None:
        cell['rating_sum'] += Decimal(rating)
        cell['rating_n'] += 1

def book_points(bucket, keys, limit=None):
    chosen = [key for key in keys if key in bucket]
    if limit is not None:
        chosen = chosen[:limit]
    return [{'label': bucket[key]['label'], 'value': bucket[key]['count']} for key in chosen]

def average_points(bucket, keys, limit=None):
    points = []
    for key in keys:
        cell = bucket.get(key)
        if cell is None or cell['rating_n'] == 0:
            continue
        points.append({
            'label': cell['label'],
            'value': round(float(cell['rating_sum'] / cell['rating_n']), 2),
        })
        if limit is not None and len(points) >= limit:
            break
    return points

def by_count(bucket):
    return sorted(bucket, key=lambda key: (-bucket[key]['count'], bucket[key]['label'].lower()))

def by_subject(bucket):
    return sorted(
        bucket,
        key=lambda key: (
            -bucket[key]['count'],
            len(bucket[key]['label']),
            bucket[key]['label'].lower(),
        ),
    )

def by_rated(bucket):
    return sorted(bucket, key=lambda key: (-bucket[key]['rating_n'], bucket[key]['label'].lower()))

def time_rank(key):
    if key == 'none':
        return (2, 0, 0)
    if key == 'unknown':
        return (1, 0, 0)
    if isinstance(key, tuple):
        return (0, key[0], key[1])
    return (0, key, 0)

def time_keys(bucket, skip_unknown):
    skipped = {'none', 'unknown'} if skip_unknown else set()
    return sorted((key for key in bucket if key not in skipped), key=time_rank)

def reading_breakdowns(rows):
    status = {key: blank_cell(STATUS_LABELS[key]) for key in ('want_to_read', 'reading', 'finished')}
    subject = {}
    author = {}
    rating = {}
    finished_year = {}
    publish_year = {}
    prepared = []
    for row in rows:
        published = row['first_publish_year']
        prepared.append((
            row,
            json_list(row['subjects'])[:15],
            json_list(row['authors'])[:5],
            published,
        ))
    for row, subjects, authors, published in prepared:
        score = row['rating']
        touch(status, row['status'], STATUS_LABELS.get(row['status'], row['status']), score)
        for name in subjects:
            touch(subject, name.casefold(), name, score)
        for name in authors:
            touch(author, name.casefold(), name, score)
        if score is None:
            touch(rating, 'none', 'No rating', None)
        else:
            label = f'{Decimal(score):.2f}'
            touch(rating, label, label, score)
        if row['status'] != 'finished':
            touch(finished_year, 'none', 'Not finished', score)
        else:
            year_finished = row['finished_year']
            if year_finished is None:
                touch(finished_year, 'unknown', 'Year unknown', score)
            else:
                touch(finished_year, int(year_finished), str(int(year_finished)), score)
        if published is None:
            touch(publish_year, 9999, 'Unknown', score)
        else:
            decade = (int(published) // 10) * 10
            touch(publish_year, decade, f'{decade}s', score)

    status_keys = ['want_to_read', 'reading', 'finished']
    year_keys = time_keys(finished_year, skip_unknown=False)
    rated_year_keys = time_keys(finished_year, skip_unknown=True)
    publish_keys = sorted(publish_year)
    return {
        'books': {
            'status': book_points(status, status_keys),
            'subject': book_points(subject, by_subject(subject)),
            'author': book_points(author, by_count(author), 10),
            'rating': book_points(rating, ['none', *(f'{Decimal("0.25") * i:.2f}' for i in range(21))]),
            'finished_year': book_points(finished_year, year_keys),
            'publish_year': book_points(publish_year, publish_keys),
        },
        'average_rating': {
            'status': average_points(status, status_keys),
            'subject': average_points(subject, by_subject(subject)),
            'author': average_points(author, by_rated(author), 10),
            'finished_year': average_points(finished_year, rated_year_keys),
            'publish_year': average_points(publish_year, publish_keys),
        },
    }

@app.get('/stats/reading')
def reading_stats(user_id: int = Depends(current_user_id), year: int | None = None):
    if year is None:
        year = date.today().year
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select e.status, e.finished_year, e.finished_month, b.subjects, b.authors,
                       b.first_publish_year, r.rating
                from library_entries e
                join books b on b.id = e.book_id
                left join reviews r on r.user_id = e.user_id and r.book_id = e.book_id
                where e.user_id = %s
                ''',
                (user_id,)
            )
            rows = cursor.fetchall()
            cursor.execute(
                '''
                select target_books from goals
                where user_id = %s and year = %s
                ''',
                (user_id, year)
            )
            goal = cursor.fetchone()
            cursor.execute(
                '''
                select rating from reviews
                where user_id = %s
                ''',
                (user_id,)
            )
            ratings = [Decimal(row['rating']) for row in cursor.fetchall()]
    
    finished = 0
    in_progress = 0
    finished_this_year = 0
    subject_counts = {}
    for row in rows:
        if row['status'] == 'finished':
            finished += 1
            if row['finished_year'] is not None and int(row['finished_year']) == year:
                finished_this_year += 1
        elif row['status'] == 'reading':
            in_progress += 1
        subjects = row['subjects']
        if isinstance(subjects, str):
            subjects = json.loads(subjects)
        for subject in subjects or []:
            subject_counts[subject] = subject_counts.get(subject, 0) + 1
    
    target = None if goal is None else goal['target_books']
    top_subjects = sorted(
        subject_counts,
        key=lambda name: (-subject_counts[name], len(name), name.lower()),
    )[:8]
    return {
        'year': year,
        'books_finished': finished,
        'books_in_progress': in_progress,
        'finished_this_year': finished_this_year,
        'goal_target': target,
        'goal_progress': None if target in (None, 0) else finished_this_year / target,
        'top_subjects': top_subjects,
        'average_rating': None if not ratings else sum(ratings) / len(ratings),
        'ratings_distribution': {
            str(star): ratings.count(star)
            for star in (Decimal('0.25') * i for i in range(21))
        },
        'breakdowns': reading_breakdowns(rows),
    }
