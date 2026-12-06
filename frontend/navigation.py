"""Navigation callbacks select destinations, never grant a role or read records."""
import streamlit as st


def navigate(page, *, review_id=None, submission_id=None):
    st.session_state["compass_navigation"] = page
    if review_id is not None:
        st.session_state["dashboard_history_target"] = str(review_id)
        st.session_state["history_page"] = 1
    if submission_id is not None:
        st.session_state["dashboard_submission_target"] = str(submission_id)
        st.session_state["inbox_page"] = 1
