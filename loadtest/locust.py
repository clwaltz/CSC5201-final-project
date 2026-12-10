import os
from locust import HttpUser, constant, task

class SearchUser(HttpUser):
    wait_time = constant(0)

    @task
    def search(self):
        self.client.get('/books/search?q=dune&limit=5')

class LibraryUser(HttpUser):
    wait_time = constant(0)

    def on_start(self):
        response = self.client.post('/auth/login', json={
            'email': os.environ['LOAD_EMAIL'],
            'password': os.environ['LOAD_PASSWORD'],
        })
        self.token = response.json()['access_token']

    @task
    def library(self):
        self.client.get('/library', headers={
            'Authorization': f'Bearer {self.token}',
        })