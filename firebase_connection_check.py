import json

import firebase_admin
import streamlit as st
from firebase_admin import credentials, firestore


@st.cache_resource
def connect_firebase():
    """Initialize the server connection once."""
    try:
        app = firebase_admin.get_app("scenesound")
    except ValueError:
        service_account = json.loads(
            st.secrets["firebase"]["service_account_json"]
        )
        credential = credentials.Certificate(service_account)

        app = firebase_admin.initialize_app(
            credential,
            name="scenesound",
        )

    return firestore.client(app=app)


st.title("SceneSound Firebase connection check")

if st.button("Check Firestore connection"):
    try:
        db = connect_firebase()

        # Execute a small read to verify credentials and database access.
        # An empty collection is fine; nothing is created or modified.
        db.collection("_connection_check").limit(1).get()

        st.success("Connected to Firebase and Firestore.")
    except Exception as error:
        st.error(f"{type(error).__name__}: {error}")