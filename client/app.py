import os

import httpx
import streamlit as st

GATEWAY = os.environ.get("GATEWAY_URL", "http://localhost:8000")

st.set_page_config(page_title='BookSmart', layout='wide')

def api(method, path, body=None, params=None):
    headers = {}
    token = st.session_state.get('token')
    if token:
        headers['Authorization'] = f'Bearer {token}'
    response = httpx.request(
        method,
        f'{GATEWAY}{path}',
        headers=headers,
        json=body,
        params=params,
        timeout=30
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {'detail': response.text}
    return response.status_code, payload

def show_result(status, payload):
    if status >= 400:
        detail = payload.get('detail', payload) if isinstance(payload, dict) else payload
        st.error(f'{status}: {detail}')
        return False
    return True

def login_page():
    st.header('Account')
    login, register = st.tabs(['Log in', 'Register'])
    with login:
        email = st.text_input('Email', key='login_email')
        password = st.text_input('Password', type='password', key='login_password')
        if st.button('Log in'):
            status, payload = api('POST', '/auth/login', {'email': email, 'password': password})
            if show_result(status, payload):
                st.session_state.token = payload["access_token"]
                _, me = api("GET", "/auth/me")
                st.session_state.user = me
                st.rerun()
    with register:
        reg_email = st.text_input('Email', key='reg_email')
        reg_name = st.text_input('Display name')
        reg_password = st.text_input('Password', type='password', key='reg_password')
        if st.button('Create account'):
            status, payload = api('POST', '/auth/register', {'email': reg_email, 'password': reg_password, 'display_name': reg_name})
            if show_result(status, payload):
                st.success('Account created. Log in with that email')

def search_page():
    st.header('Search')
    query = st.text_input('Title, author, or keyword')
    if st.button('Search') and query:
        status, payload = api('GET', '/books/search', params={'q': query})
        if show_result(status, payload):
            st.session_state.search_results = payload.get('books', [])
    for book in st.session_state.get('search_results', []):
        st.subheader(book['title'])
        st.write(book.get('authors'))
        if book.get('cover_url'):
            # st.image(book['cover_url'], width=120)
            st.markdown(
                f'<img src="{book["cover_url"]}" width="120">',
                unsafe_allow_html=True,
            )
        if st.session_state.get('token') and st.button('Add to library', key=f'add-{book['id']}'):
            status, payload = api('POST', '/library', {'book_id': book['id']})
            if show_result(status, payload):
                st.success('Added')

def library_page():
    st.header("My library")
    status, payload = api("GET", "/library")
    if not show_result(status, payload):
        return
    view = st.selectbox(
        "View",
        ["all", "want_to_read", "reading", "finished"],
        format_func=lambda value: "All" if value == "all" else value.replace("_", " "),
    )
    shown = 0
    for entry in payload.get("entries", []):
        if view != "all" and entry["status"] != view:
            continue
        st.subheader(entry["title"])
        status_value = st.selectbox(
            "Status",
            ["want_to_read", "reading", "finished"],
            index=["want_to_read", "reading", "finished"].index(entry["status"]),
            key=f"status-{entry['book_id']}",
        )
        choices = [None, *(i * 0.25 for i in range(21))]
        current = entry.get("rating")
        selected = 0 if current is None else min(
            range(1, len(choices)),
            key=lambda index: abs(choices[index] - float(current)),
        )
        rating = st.selectbox(
            "Rating",
            choices,
            index=selected,
            format_func=lambda value: "No rating" if value is None else f"{value:.2f}",
            key=f"rating-{entry['book_id']}",
        )
        finished_year = None
        if status_value == "finished":
            year_text = st.text_input(
                "Year finished",
                value="" if entry.get("finished_year") is None else str(entry["finished_year"]),
                key=f"year-{entry['book_id']}",
                placeholder="Optional",
            )
            if year_text.strip():
                finished_year = int(year_text) if year_text.strip().isdigit() else year_text.strip()
        if st.button("Save", key=f"save-{entry['book_id']}"):
            if status_value == "finished" and isinstance(finished_year, str):
                st.error("Year must be a number")
            else:
                saved, body = api(
                    "PATCH",
                    f"/library/{entry['book_id']}",
                    {
                        "status": status_value,
                        "rating": rating,
                        "finished_year": finished_year,
                        "finished_month": None,
                        "finished_day": None,
                    },
                )
                if show_result(saved, body):
                    st.success("Saved")
        if st.button("Remove", key=f"remove-{entry['book_id']}"):
            removed, removed_body = api("DELETE", f"/library/{entry['book_id']}")
            if show_result(removed, removed_body):
                st.rerun()
        shown += 1
    if shown == 0 and view == "all":
        st.write("Nothing saved yet. Add a book from Search.")
    elif shown == 0:
        st.write("No books with that status.")

def goals_page():
    st.header("Goals")
    year = st.number_input("Year", min_value=2000, max_value=2100, value=2026)
    target = st.number_input("Books to finish", min_value=1, value=12)
    if st.button("Set goal"):
        status, payload = api("POST", "/goals", {"year": int(year), "target_books": int(target)})
        if show_result(status, payload):
            st.success("Goal saved")
    status, payload = api("GET", "/goals")
    if show_result(status, payload):
        st.write(payload.get("goals", []))

def stats_page():
    st.header("Reading stats")
    status, payload = api("GET", "/stats/reading")
    if not show_result(status, payload):
        return
    st.metric("Finished", payload["books_finished"])
    st.metric("In progress", payload["books_in_progress"])
    st.metric("Finished this year", payload["finished_this_year"])
    st.write("Goal progress", payload["goal_progress"])
    st.write("Average rating", payload["average_rating"])
    st.write("Top subjects", payload["top_subjects"])
    breakdowns = payload.get("breakdowns") or {}
    measures = {"books": "Books", "average_rating": "Average rating"}
    groups = {
        "status": "status",
        "subject": "subject",
        "author": "author",
        "rating": "rating",
        "finished_year": "year finished",
        "publish_year": "publish decade",
    }
    measure = st.selectbox(
        "Show",
        list(measures),
        format_func=lambda value: measures[value],
        key="stats_measure",
    )
    group_keys = [
        key for key in groups
        if not (measure == "average_rating" and key == "rating")
    ]
    if st.session_state.get("stats_group") not in group_keys:
        st.session_state.stats_group = group_keys[0]
    group = st.selectbox(
        "per",
        group_keys,
        format_func=lambda value: groups[value],
        key="stats_group",
    )
    points = breakdowns.get(measure, {}).get(group, [])
    st.subheader(f"{measures[measure]} per {groups[group]}")
    if points:
        import pandas as pd
        st.bar_chart(pd.DataFrame(
            {"value": [point["value"] for point in points]},
            index=[point["label"] for point in points],
        ))
    else:
        st.write("Nothing to chart for that choice.")
    st.bar_chart(payload["ratings_distribution"])

def recommendations_page():
    st.header("Recommendations")
    st.info("The recommendation service is not connected yet.")

 
pages = {
    'Search': search_page,
    'Library': library_page,
    'Goals': goals_page,
    'Stats': stats_page,
    'Recommendations': recommendations_page
} 

st.sidebar.title('BookSmart')
if st.session_state.get('user'):
    st.sidebar.write(st.session_state.user.get('display_name'))
    if st.sidebar.button('Log out'):
        st.session_state.clear()
        st.rerun()
    choice = st.sidebar.radio('Go to', list(pages))
    pages[choice]()
else:
    login_page()