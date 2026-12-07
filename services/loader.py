import pandas as pd
import streamlit as st

from services.analytics import build_anime_dataframe
from services.mal_api import MALAPIError, get_mal_client_id, get_user_anime_list


def load_anime_dataframe(
    username: str, spinner_text: str = "Chargement des données en cache..."
) -> pd.DataFrame:
    """Load a user's anime list as a DataFrame, or show the error and stop."""
    try:
        client_id = get_mal_client_id()
        with st.spinner(spinner_text):
            entries = get_user_anime_list(username, client_id)
    except MALAPIError as exc:
        st.error(str(exc))
        st.stop()
    return build_anime_dataframe(entries)


def require_username(message: str) -> str:
    """Return the analysed username, or display a hint and stop the page."""
    username = st.session_state.get("mal_username")
    if not username:
        st.info(message)
        st.stop()
    return username
