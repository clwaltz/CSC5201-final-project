import os

import streamlit as st

gateway_url = os.environ.get("GATEWAY_URL", "http://localhost:8000")

st.set_page_config(page_title="Book Tracker")
st.title("Book Tracker")
st.write("Search, library, goals, and recommendations will live here.")
st.write(f"Gateway: {gateway_url}")
