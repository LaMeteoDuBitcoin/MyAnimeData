import streamlit as st

from services.analytics import summarize_anime_list
from services.loader import load_anime_dataframe
from services.mal_api import get_user_anime_list

st.caption("01  ·  PROFIL")
st.title("Mon profil AniViz")
st.markdown(
    "Saisissez un nom d'utilisateur MyAnimeList dont l'anime list est publique."
)

saved_username = st.session_state.get("mal_username", "")
form_column, note_column = st.columns([1.4, 1], gap="large")
with form_column, st.container(border=True), st.form("mal_username_form"):
    username_input = st.text_input(
        "Nom d'utilisateur MyAnimeList",
        value=saved_username,
        placeholder="ex. votre_nom",
    )
    submitted = st.form_submit_button("Analyser mon profil")

with note_column, st.container(border=True):
    st.subheader("Votre liste reste la source")
    st.write(
        "AniViz lit les informations publiques de votre anime list. "
        "Aucune donnée de visionnage n'est inventée."
    )
    st.caption("Le profil MAL doit être public.")

if submitted:
    username = username_input.strip()
    if not username:
        st.error("Le nom d'utilisateur MyAnimeList est obligatoire.")
    else:
        st.session_state["mal_username"] = username

username = st.session_state.get("mal_username")
if not username:
    st.info("Entrez un nom d'utilisateur ci-dessus pour charger son anime list.")
    st.stop()

refresh_column, cache_column = st.columns([1, 2])
with refresh_column:
    if st.button(
        "Actualiser les données MAL",
        help="Ignore le cache et recharge la liste.",
    ):
        get_user_anime_list.clear()
with cache_column:
    st.caption("Les données sont mises en cache pendant une heure.")

anime_df = load_anime_dataframe(
    username, "Chargement de l'anime list depuis MyAnimeList..."
)
summary = summarize_anime_list(anime_df)
st.subheader(f"Anime list de {username}")

metrics = st.columns(4)
metrics[0].metric("Anime dans la liste", summary["total_anime"])
metrics[1].metric(
    "Terminés",
    summary["completed"],
    f"{summary['completion_percentage']:.1f} % de la liste",
)
metrics[2].metric("Épisodes vus", f"{summary['episodes_watched']:,}".replace(",", " "))
average_score = summary["average_score"]
metrics[3].metric(
    "Note moyenne",
    f"{average_score:.2f} / 10" if average_score is not None else "Non notée",
    f"{summary['rated_count']} anime notés",
)

st.subheader("Répartition par statut")
status_counts = summary["status_counts"]
status_columns = st.columns(len(status_counts))
for column, (status, count) in zip(status_columns, status_counts.items(), strict=True):
    column.metric(status, count)

if anime_df.empty:
    st.info("Cette anime list ne contient pas encore d'entrée.")
