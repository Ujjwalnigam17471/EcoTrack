import streamlit as st

from utils.auth import (
    DEMO_PASSWORD,
    DEMO_USERNAME,
    get_active_user,
    login_user,
)


def render_login():
    st.title("EcoTrack sign in")
    st.caption("Use your EcoTrack account to continue.")
    st.info(
        f"Demo login — username: `{DEMO_USERNAME}` · password: `{DEMO_PASSWORD}`"
    )
    st.caption(
        "The demo account has Supervisor access. Disable it before exposing this "
        "app beyond a local demo."
    )
    with st.form("ecotrack_login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", width="stretch")
    if submitted:
        user = login_user(username, password)
        if user:
            st.session_state["ecotrack_user"] = user
            st.rerun()
        st.error("Invalid username or password, or the account is inactive.")


def require_login(roles=None):
    user = st.session_state.get("ecotrack_user")
    if user:
        user = get_active_user(user["user_id"])
        if user is None:
            st.session_state.pop("ecotrack_user", None)
            st.warning("Your account is inactive. Sign in with an active account.")
    if user is None:
        render_login()
        st.stop()

    if roles and user["role"] not in roles:
        st.error("You do not have permission to access this page.")
        st.stop()

    with st.sidebar:
        st.caption(f"Signed in as **{user['username']}**")
        st.caption(f"Role: {user['role']}")
        if st.button("Sign out", width="stretch"):
            st.session_state.pop("ecotrack_user", None)
            st.rerun()
    return user