import os

from app.db import connect
from app.openlibrary import save_shelf, works_for_shelf

SHELVES = ['trending', 'fantasy', 'mystery', 'romance', 'science_fiction']

def shelf_loaded(cursor, shelf):
    cursor.execute(
        'select 1 from book_shelves where shelf = %s limit 1',
        (shelf,),
    )
    return cursor.fetchone() is not None

def main():
    os.environ.setdefault(
        'DATABASE_URL',
        'mysql://booktracker:booktracker@localhost:3307/booktracker'
    )
    force = os.environ.get('SEED_FORCE') == '1'
    with connect() as connection:
        with connection.cursor() as cursor:
            for shelf in SHELVES:
                if not force and shelf_loaded(cursor, shelf):
                    print(f'skipped {shelf}')
                    continue
                save_shelf(cursor, shelf, works_for_shelf(shelf))
                print(f'saved {shelf}')

if __name__ == '__main__':
    main()
