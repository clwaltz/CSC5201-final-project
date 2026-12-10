import os

from fastapi import FastAPI, HTTPException, Query

from app.db  import connect
from app.openlibrary import save_work, search_works

app = FastAPI(title='Catalog Service')

def rows_to_books(rows):
    books = []
    for row in rows:
        authors = row['authors']
        subjects = row['subjects']
        books.append({
            'id': row['id'],
            'title': row['title'],
            'authors': authors if isinstance(authors, list) else authors,
            'subjects': subjects if isinstance(subjects, list) else subjects,
            'cover_url': row['cover_url'],
            'first_publish_year': row['first_publish_year']
        })
    return books

@app.get('/health')
def health():
    return {'status': 'ok', 'service': os.environ.get('SERVICE_NAME', 'catalog')}

@app.get('/books/shelves')
def shelves():
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select s.shelf, s.position, b.id, b.title, b.authors,
                b.subjects, b.cover_url, b.first_publish_year
                from book_shelves s
                join books b on b.id = s.book_id
                order by s.shelf, s.position
                '''
            )
            grouped = {}
            for row in cursor.fetchall():
                grouped.setdefault(row['shelf'], []).append(row)
        return {
            'shelves': [
                {'name': name, 'books': rows_to_books(items)}
                for name, items in grouped.items()
            ]
        }

@app.get('/books/search')
def search(q: str = Query(min_length=1), limit: int = 50):
    found = search_works(q, limit)
    books = []
    with connect() as connection:
        with connection.cursor() as cursor:
            for work in found:
                book = save_work(cursor, work)
                if book is not None:
                    books.append(book)
    return {'books': books}

@app.get('/books/{book_id}')
def book(book_id: int):
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                select id, title, authors, subjects, description,
                cover_url, first_publish_year
                from books where id = %s
                ''',
                (book_id,)
            )
            row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail='Book not found')
    return row