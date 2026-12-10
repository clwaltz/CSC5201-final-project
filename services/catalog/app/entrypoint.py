import os
import sys
import time

def main():
    from app.seed import main as seed

    for attempt in range(30):
        try:
            seed()
            break
        except Exception as error:
            print(f'seed attempt {attempt + 1} failed: {error}', file=sys.stderr)
            if attempt == 29:
                print('starting without a fresh seed', file=sys.stderr)
            else:
                time.sleep(2)
    os.execvp(
        sys.executable,
        [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8000'],
    )

if __name__ == '__main__':
    main()
