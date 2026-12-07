# CSC 5201 Final Project Roadmap

Potential Name: BookSmart?

**Book Tracker and Recommendation Platform**
Colton Waltz

Sources: Microservices Final Project assignment, Waltz CSC5201 Final Project Proposal.

This file is the working plan. The proposal allows later changes. If scope changes, update the [Decisions](#9-decisions-and-running-notes) and [Phase status](#phase-status) sections at the bottom.

The assignment PDF does not state a due date. Fill that in below and schedule phases backward from it.

- **Due date:** ____________________
- **Presentation date:** ____________________

---

## 1. What the project is

A book tracker for people who want more than a shelf and a star rating. Users search for books, keep a personal library, track reading progress, rate and review books, set reading goals, and see statistics about their history and preferences. Recommendations come from a machine learning service that uses reading history and ratings.

Book records come from an external API (Open Library) and are cached in our own database with user activity. The product emphasis, compared with Goodreads, is analytics and personalized recommendations.

**Learning objective:** design, build, and deploy a microservice application with an integrated ML service.

---



## 2. How this maps to the grade



### Minimum requirements (85%)

All four are required.

- [ ] Multiple endpoints across one or more services, plus an application that calls those services over REST.
- [ ] Deployed in containers on a cloud platform.
- [ ] Access control on at least one endpoint. Plan: protect every user-specific and admin endpoint with JWT. Public book search can stay open.
- [ ] Usage statistics recorded per endpoint, readable from an admin endpoint. This is API traffic (method, path, count, latency), separate from the user's reading statistics. Both exist in this app. Keep them separate.



### Additional requirements (15% plus extra credit)

One is enough. This plan includes two as committed scope, and the rest as stretch.

**Committed** (the proposal already depends on these):

- [ ] Storage system, containerized. PostgreSQL in Docker locally, and the same container or a managed cloud database in deployment.
- [ ] Machine learning service. Recommendation service trained on ratings and reading history.

**Stretch**, only after the committed items run end to end:

- [ ] Event streaming with Kafka. Library service publishes rating and progress events. Recommendation service consumes them and refreshes that user's profile. You already have a Kafka lab, so this is the highest-value extra if time remains.
- [ ] Tests and a small monitoring story. pytest for services, plus the usage-stats endpoint and structured logs. The load test in Phase 8 also feeds the required performance section of the report.
- [ ] Kubernetes. Only if deployment on plain containers is already done and stable. Start with Compose.

The app's analytics and recommendations also support the "novel design and usefulness" item. Call that out in the report. The technical items above still have to be in the build.

### Submission

Required regardless of feature scope.

- [ ] GitHub repository.
- [ ] README: what the app is, how to install and run it, API documentation, and at least one simple use case walked through with example requests.
- [ ] Report and short in-class presentation:
  - Snapshots and short descriptions of using the app.
  - Performance report: response latency under increasing load.
  - Live demo if you can.
  - Project post mortem.
  - Feedback on the assignment.

**Grade-critical items to protect if you fall behind:** JWT on user endpoints, the admin usage endpoint, Docker on a cloud host, the README, and a latency test. Cut Kubernetes first, then Kafka, then polish on the UI.

---



## 3. Architecture

```mermaid
flowchart TD
    client["Streamlit client<br/>search, library, goals,<br/>stats, recommendations"]
    gateway["API gateway<br/>auth check, routing,<br/>per-endpoint usage log"]
    catalog["catalog service"]
    library["library service"]
    rec["recommendation service (ML)"]
    ol["Open Library<br/>(external API)"]
    db["PostgreSQL<br/>books, users, library,<br/>ratings, goals, usage"]

    client -->|"REST + JWT"| gateway
    gateway --> catalog
    gateway --> library
    gateway --> rec
    catalog --> ol
    catalog --> db
    library --> db
    rec --> db
```



Auth is its own service. The gateway calls it to validate tokens. Other services trust the gateway on the internal network and do not each reimplement login.

**Why a gateway:** access control and usage statistics live in one place, which makes the two grading requirements easy to demonstrate. The client never calls catalog, library, or recommendations directly.

### Services and their jobs


| Service                  | Job                                                                                                                                                                                    |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `auth-service`           | Register, login, issue JWT, user profile, roles (`user`, `admin`).                                                                                                                     |
| `catalog-service`        | Search and fetch books from Open Library. Cache book records in Postgres so library and recommendations do not depend on the external API being up for books the user already touched. |
| `library-service`        | Personal library, reading status, progress, ratings, reviews, reading goals, and reading analytics (the product statistics).                                                           |
| `recommendation-service` | Build a user taste profile from highly rated and finished books. Return ranked book suggestions. Cold start when a user has little history.                                            |
| `gateway`                | Single public entry. Forwards to the four services. Rejects missing or invalid tokens on protected routes. Writes one usage row per request.                                           |
| `client`                 | Streamlit. Talks only to the gateway. Fits the Python stack already used in this course (Python 3.12, uv).                                                                             |


**Local run:** docker-compose brings up Postgres, the four services, the gateway, and the client.

**Cloud run:** same images. Simplest reliable target is a single cloud VM running docker-compose. Move to a managed container service (Cloud Run, Azure Container Apps, or similar) only after compose-on-a-VM works. Kubernetes is stretch, not the first deploy.

---



## 4. API sketch

Paths below are the public gateway paths. Keep this list updated when you implement. The README should match this section.

### Auth

Public, except profile.


| Method | Path             | Body / notes                           |
| ------ | ---------------- | -------------------------------------- |
| `POST` | `/auth/register` | `{email, password, display_name}`      |
| `POST` | `/auth/login`    | `{email, password}` → `{access_token}` |
| `GET`  | `/auth/me`       | Current user (JWT)                     |




### Catalog

Public.


| Method | Path                      | Notes                                          |
| ------ | ------------------------- | ---------------------------------------------- |
| `GET`  | `/books/search?q=&limit=` | Search Open Library, cache hits                |
| `GET`  | `/books/{book_id}`        | Cached record; fetch from Open Library on miss |




### Library

JWT, role `user`.


| Method   | Path                         | Notes                            |
| -------- | ---------------------------- | -------------------------------- |
| `GET`    | `/library`                   | My books and statuses            |
| `POST`   | `/library`                   | Add a book                       |
| `PATCH`  | `/library/{book_id}`         | Status, progress percent, dates  |
| `DELETE` | `/library/{book_id}`         | Remove from library              |
| `POST`   | `/library/{book_id}/reviews` | `{rating 1-5, review text}`      |
| `GET`    | `/library/{book_id}/reviews` | Reviews for a book               |
| `GET`    | `/goals`                     | My goals                         |
| `POST`   | `/goals`                     | `{year, target_books}`           |
| `PATCH`  | `/goals/{goal_id}`           | Update a goal                    |
| `GET`    | `/stats/reading`             | Reading analytics for the caller |




### Recommendations

JWT, role `user`.


| Method | Path                                 | Notes               |
| ------ | ------------------------------------ | ------------------- |
| `GET`  | `/recommendations?limit=`            | Ranked suggestions  |
| `GET`  | `/recommendations/similar/{book_id}` | Books like this one |




### Admin

JWT, role `admin`.


| Method | Path           | Notes                                                                                                   |
| ------ | -------------- | ------------------------------------------------------------------------------------------------------- |
| `GET`  | `/admin/usage` | Counts and latency by endpoint. Fields: `method`, `path`, `count`, `avg_ms`, `p95_ms`, `last_called_at` |




### Health

Public. Useful in deploy, not part of the product.


| Method | Path      | Notes           |
| ------ | --------- | --------------- |
| `GET`  | `/health` | On each service |


**Reading statuses:** `want_to_read`, `reading`, `finished`.

**Protected** means: no token or a bad token returns `401`. A user token on `/admin/usage` returns `403`. Show both in the demo and the report.

---



## 5. Data model (Postgres)


| Table             | Columns                                                                                                                                        | Constraints                   |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------- |
| `users`           | `id`, `email`, `password_hash`, `display_name`, `role`, `created_at`                                                                           |                               |
| `books`           | `id` (internal), `open_library_key`, `title`, `authors`, `subjects`, `description`, `cover_url`, `first_publish_year`, `raw_json`, `cached_at` |                               |
| `library_entries` | `id`, `user_id`, `book_id`, `status`, `progress_percent`, `started_at`, `finished_at`, `updated_at`                                            | unique (`user_id`, `book_id`) |
| `reviews`         | `id`, `user_id`, `book_id`, `rating`, `body`, `created_at`                                                                                     | unique (`user_id`, `book_id`) |
| `goals`           | `id`, `user_id`, `year`, `target_books`                                                                                                        | unique (`user_id`, `year`)    |
| `endpoint_usage`  | `id`, `method`, `path`, `status_code`, `latency_ms`, `user_id` (nullable), `called_at`                                                         |                               |


The admin endpoint aggregates `endpoint_usage`. Write a row from the gateway after every proxied request. Do this from day one of the gateway, even before the admin screen exists.

Recommendations do not need their own tables at first. Compute from `reviews` and `library_entries`. If that gets slow, cache a row per user: `user_id`, `profile_vector`, `updated_at`.

---



## 6. Recommendation approach

Keep the model small and explainable. The report needs you to describe it.

**Content-based profile, scikit-learn:**

- Each cached book becomes a feature vector from subjects/genres and authors (TF-IDF or a simple multi-hot encoding).
- A user's profile is the average of vectors for books they rated 4–5 or marked finished, weighted by rating.
- Rank cached books the user has not finished by cosine similarity to that profile.
- Cold start (no ratings yet): return highly rated books in popular subjects, or similar-to-this-book results if they pass a book id.

Train or rebuild a user's profile when they ask for recommendations. A background retrain on a Kafka event is the stretch version, not the first version.

Ship a correct pipeline with a clear explanation before tuning. That is what scores the ML requirement. Tune after the demo path works.

---



## 7. Build phases

Do the phases in order. Each phase ends with something you can run and show. Check the boxes as you go.

### Suggested effort


| Phase | Share | Focus                                                       |
| ----- | ----- | ----------------------------------------------------------- |
| 0     | 5%    | Repo and local platform                                     |
| 1     | 10%   | Catalog                                                     |
| 2     | 10%   | Auth                                                        |
| 3     | 20%   | Library                                                     |
| 4     | 15%   | Client                                                      |
| 5     | 10%   | Usage stats                                                 |
| 6     | 15%   | Recommendations                                             |
| 7     | 10%   | Cloud deploy                                                |
| 8     | 5%    | Report and presentation. Start notes during earlier phases. |




### Phase 0 — Repo and local platform

**Goal:** empty services boot, Postgres is up, README exists.

- [ ] Create the GitHub repo early. The assignment wants the code there.
- [ ] Layout:

```text
gateway/
services/auth/
services/catalog/
services/library/
services/recommendations/
client/
deploy/          docker-compose.yml, Dockerfiles referenced from here
tests/
loadtest/
README.md
```

- [ ] Python 3.12, uv, FastAPI for every service. One pyproject per service so images stay independent.
- [ ] docker-compose: Postgres only at first, then add services as they exist.
- [ ] Shared conventions: JSON errors as `{detail}`, `/health`, env vars for `DATABASE_URL` and service base URLs. No secrets in git. Use a `.env.example`.
- [ ] README skeleton with the four headings you will be graded on: description, installation, API, use cases.

**Done when:** `docker compose up` brings up Postgres, and a placeholder gateway returns `GET /health`.

### Phase 1 — Catalog service

**Goal:** search works without any user accounts. Unblocks the UI and library.

- [ ] Open Library search: [https://openlibrary.org/search.json](https://openlibrary.org/search.json)
- [ ] Map results into the books table (title, authors, subjects, cover, key).
- [ ] `GET /books/search` and `GET /books/{book_id}`.
- [ ] On get-by-id, return the cache, otherwise fetch and store.
- [ ] Dockerfile and compose service.
- [ ] Gateway routes `/books/*` to catalog. No auth yet.

**Done when:** curl through the gateway searches books and a second request for the same book is served from Postgres.

### Phase 2 — Auth service

**Goal:** users can register and log in. Tokens exist before library data does.

- [ ] `users` table, password hashing (passlib/bcrypt or argon2).
- [ ] `POST /auth/register`, `POST /auth/login`, `GET /auth/me`.
- [ ] JWT with `sub`, `role`, expiry. Seed one admin user via env vars on startup.
- [ ] Gateway validates the bearer token and forwards user id and role as internal headers. Other services read those headers. Only the gateway is public.

**Done when:** register, login, and `GET /auth/me` work through the gateway, and a bad token returns `401`.

### Phase 3 — Library service

**Goal:** the product's core tracking features work over the API.

- [ ] Add, list, update, remove library entries.
- [ ] Status and progress updates.
- [ ] Create and update a rating and review (one per user per book).
- [ ] Reading goals for a year. Progress is finished books in that year divided by target.
- [ ] `GET /stats/reading`: books finished, books in progress, average rating, top subjects, goal progress, ratings distribution.
- [ ] All of these routes require JWT at the gateway.
- [ ] Users only see and edit their own rows.

**Done when:** a script or curl session can sign up, save a book, rate it, set a goal, and read stats, and a second user cannot see the first user's library.

### Phase 4 — Streamlit client

**Goal:** a person can use the app without curl. These screens become the report snapshots.

- [ ] Login and register.
- [ ] Search results and book detail.
- [ ] My library with status and progress controls.
- [ ] Rate and review on the book page.
- [ ] Goals page.
- [ ] Reading stats page (charts are fine; Plotly is already in your stack).
- [ ] Recommendations page can be a placeholder until Phase 6.
- [ ] Client calls only the gateway and stores the token in session state.

**Done when:** you can perform the Phase 3 script entirely from the UI. Take screenshots as you finish each page. Capture them while the page is fresh.

### Phase 5 — Usage statistics and admin endpoint

**Goal:** close the last minimum requirement.

- [ ] Gateway writes `endpoint_usage` after each proxied call (method, route template, status, latency, user id if any). Use the route template (`/books/{book_id}`), not the raw id, so stats group by endpoint.
- [ ] `GET /admin/usage` aggregates count, avg latency, p95, last call.
- [ ] Admin role required. Confirm `401` and `403` in the demo.
- [ ] Optional Streamlit admin page if the admin logs in. curl is enough for the requirement. A page is better for screenshots.

**Done when:** after normal use, `/admin/usage` shows non-zero counts for several endpoints, and a non-admin cannot read it.

### Phase 6 — Recommendation service

**Goal:** the ML requirement and the main product difference.

- [ ] Feature vectors from book subjects and authors.
- [ ] User profile from high ratings and finished books.
- [ ] `GET /recommendations` returns books not already finished.
- [ ] `GET /recommendations/similar/{book_id}` for the cold-start and "more like this" case.
- [ ] Short comment in code and a paragraph in the README on how the profile is built. The report will reuse that paragraph.
- [ ] Wire the Streamlit recommendations page to live data.
- [ ] If history is empty, return a defined fallback and say so in the UI.

**Done when:** a user with several ratings gets stable, sensible suggestions, and a brand-new user still gets a non-empty response.

### Phase 7 — Containers on a cloud platform

**Goal:** the deployment requirement. Do this before extra credit work.

- [ ] Dockerfile for every service and the client. Compose file runs the full stack locally with one command, documented in the README.
- [ ] Pick a cloud target and write it here once chosen:
  - **Provider:** ____________________
  - **Target:** VM + docker compose, or managed containers
- [ ] Deploy the same images. Postgres as a container on that host is enough. A managed database also satisfies the storage extra.
- [ ] Public URL for the client. Gateway is the only API exposed.
- [ ] Secrets (DB password, JWT secret, admin seed) come from the host environment, not the image.
- [ ] Smoke test the deployed URL: register, search, add a book, rate it, open recommendations, open `/admin/usage` as admin.

**Done when:** someone else can open the URL and complete that smoke test, and the README install section matches the real commands.

**Stretch after this is green:**

- [ ] Kafka: library publishes `BookRated` and `ProgressUpdated`. Recommendation service updates that user's cached profile.
- [ ] pytest: auth rejection, library isolation between users, usage row written, recommendation fallback.
- [ ] Kubernetes only if the compose deploy is already boring and stable.



### Phase 8 — Evidence: load test, report, presentation

**Goal:** the submission, not new features.

**Load test** (required performance section):

- [ ] Put a script or Locust file in `loadtest/`.
- [ ] Hit at least one public endpoint (book search) and one protected endpoint (my library).
- [ ] Ramp concurrency. Record p50 and p95 latency and error rate at each step.
- [ ] One chart or table is enough. Note what you scaled (more clients, more service replicas, or both) and what the numbers say.
- [ ] Run it against the deployed environment if you can. A local compose run is still valid if the report says where it ran.

**README final pass:**

- [ ] Description of the app and the service split.
- [ ] Install and run locally (compose) and the deployed URL.
- [ ] API table matching [Section 4](#4-api-sketch).
- [ ] One use case with example requests: sign up, search, add, rate, get recommendations.
- [ ] How to log in as admin and read usage stats.

**Report:**

- [ ] Snapshots: login, search, library, rating, goals, reading stats, recommendations, admin usage, and a failed unauthorized call.
- [ ] Short caption under each snapshot.
- [ ] Architecture paragraph ([Section 3](#3-architecture) is the draft).
- [ ] ML paragraph (how recommendations are computed, including cold start).
- [ ] Performance section from the load test.
- [ ] Post mortem: what held, what slipped, what you would change. Keep a running list in [Section 9](#9-decisions-and-running-notes) so this is not written from memory.
- [ ] Feedback on the assignment. Specific is better than generic.

**Presentation:**

- [ ] Short live path: login, search, add to library, rate, show recommendations, show reading stats, show admin usage denied then allowed.
- [ ] One slide or spoken minute on architecture.
- [ ] One slide on the latency numbers.
- [ ] Leave time for the post mortem in a few sentences.

**Done when:** the repo README is enough for a classmate to run it, the report contains the snapshots and the latency table, and you have rehearsed the demo once on the deployed URL.

---



## 8. Demo script

Use this every time you think a phase is done.

1. Register a normal user. Log in.
2. Search for a book. Open it. Confirm it is stored (search again).
3. Add it to the library as "reading". Update progress. Mark finished.
4. Rate it and leave a short review.
5. Set a yearly goal. Confirm reading stats moved.
6. Rate a few more books. Open recommendations. Confirm finished books are absent from the list.
7. Call `GET /admin/usage` with the user token. Expect `403`.
8. Log in as admin. Expect counts for the routes you just used.
9. Call a protected route with no token. Expect `401`.

If a step fails, the phase is not done. Fix that before starting the next feature phase.

---



## 9. Decisions and running notes

Fill these in as you go. The post mortem is drafted from this section.

### Decisions


| Topic                | Choice                                                  |
| -------------------- | ------------------------------------------------------- |
| Language / framework | Python 3.12, FastAPI, Streamlit, uv                     |
| Book API             | Open Library (no key for search)                        |
| Database             | PostgreSQL                                              |
| Auth                 | JWT, roles `user` and `admin`                           |
| ML                   | Content-based cosine similarity on subjects and authors |
| Cloud target         | *(fill in during Phase 7)*                              |
| Kafka                | Stretch, after cloud deploy works                       |




### Cut line if behind

1. Kubernetes
2. Kafka
3. Extra charts and admin UI polish

**Keep:** JWT, admin usage endpoint, containers on a cloud host, recommendation endpoint even if the model is simple, README, screenshots, latency test.

### Post mortem notes

Date them.

- 



### Assignment feedback notes

- 



### Phase status

- [ ] Phase 0 — Repo and local platform
- [ ] Phase 1 — Catalog
- [ ] Phase 2 — Auth
- [ ] Phase 3 — Library
- [ ] Phase 4 — Client
- [ ] Phase 5 — Usage stats and admin
- [ ] Phase 6 — Recommendations
- [ ] Phase 7 — Cloud deploy
- [ ] Phase 8 — Load test, report, presentation

---



## 10. Definition of done for the course

You are ready to submit when all of these are true:

- A user can search, track, rate, set a goal, see reading stats, and get recommendations through the Streamlit app.
- Those actions go through the gateway to separate services.
- User and admin routes enforce JWT, and you can show `401` and `403`.
- `GET /admin/usage` returns per-endpoint counts and latency.
- The stack runs from Docker images on a cloud host with a public URL.
- Postgres stores books and user activity.
- The recommendation service uses reading history and ratings.
- README covers description, install, API, and a use case.
- The report has snapshots, a latency-under-load section, a post mortem, and feedback on the assignment.

