import json
from urllib.parse import urlencode

import httpx

HEADERS = {'User-Agent': 'booktracker/0.1 (waltzc@msoe.edu)'}
COVER = 'https://covers.openlibrary.org/b/id/{cover_id}-M.jpg'

def fetch_json(url):
    response = httpx.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()

def works_for_shelf(shelf, limit=20):
    if shelf == 'trending':
        url = f'https://openlibrary.org/trending/daily.json?limit={limit}'
    else:
        url = f'https://openlibrary.org/subjects/{shelf}.json?limit={limit}'
    payload = fetch_json(url)
    return payload.get('works') or payload.get('docs') or []

def search_works(query, limit=20):
    params = urlencode({
        'q': query,
        'limit': limit,
        'fields': 'key,title,author_name,cover_i,first_publish_year,subject',
    })
    return fetch_json(f'https://openlibrary.org/search.json?{params}').get('docs', [])

def save_work(cursor, work):
    cover_id = work.get('cover_i') or work.get('cover_id')
    if not cover_id:
        return None

    if 'author_name' in work:
        authors = work['author_name']
    else:
        authors = [author['name'] for author in work.get('authors', [])]

    subjects = (work.get('subject') or [])[:15]
    key = work['key']
    cursor.execute(
        '''
        insert into books (
            open_library_key, title, authors, subjects, cover_url,
            first_publish_year, raw_json
        )
        values (%s, %s, %s, %s, %s, %s, %s) as new
        on duplicate key update
            id = last_insert_id(id),
            title = new.title,
            authors = new.authors,
            subjects = if(json_length(new.subjects) = 0, books.subjects, new.subjects),
            cover_url = new.cover_url,
            first_publish_year = new.first_publish_year,
            raw_json = new.raw_json,
            cached_at = current_timestamp
        ''',
        (
            key,
            work['title'],
            json.dumps(authors),
            json.dumps(subjects),
            COVER.format(cover_id=cover_id),
            work.get('first_publish_year'),
            json.dumps({'key': key, 'title': work['title']})
        )
    )
    return {
        'id': cursor.lastrowid,
        'title': work['title'],
        'authors': authors,
        'subjects': subjects,
        'cover_url': COVER.format(cover_id=cover_id),
        'first_publish_year': work.get('first_publish_year'),
    }

def save_shelf(cursor, shelf, works):
    position = 1
    for work in works:
        book = save_work(cursor, work)
        if book is None:
            continue
        cursor.execute(
            '''
            insert into book_shelves (book_id, shelf, position)
            values (%s, %s, %s) as new
            on duplicate key update position = new.position
            ''',
            (book['id'], shelf, position)
        )
        position += 1
