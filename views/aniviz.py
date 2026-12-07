import pandas as pd
import plotly.express as px
import streamlit as st

from services.analytics import (
    STATUS_LABELS,
    build_archetype,
    build_drop_rate_by_genre,
    build_genre_counts,
    build_monthly_activity,
    build_score_distribution,
    build_score_gaps,
    build_studio_ranking,
    build_year_distribution,
    compute_hipster_profile,
    compute_watch_time,
    estimate_backlog,
    find_favorite_decade,
    summarize_score_gaps,
)
from services.loader import load_anime_dataframe, require_username

PAPER = "#F6F1E7"
INK = "#292723"
VERMILLION = "#B64735"
INDIGO = "#394266"
CHART_COLORS = [VERMILLION, INDIGO, "#A97936", "#647261", "#9A6E72"]
GRID = "#DED7CA"


def style_figure(figure):
    figure.update_layout(
        paper_bgcolor=PAPER,
        plot_bgcolor=PAPER,
        font={"family": "Georgia, serif", "color": INK},
        margin={"l": 12, "r": 12, "t": 28, "b": 12},
        legend={"font": {"color": INK}},
    )
    axis_style = {
        "showgrid": True,
        "gridcolor": GRID,
        "zerolinecolor": GRID,
        "linecolor": GRID,
        "tickfont": {"color": INK},
        "title_font": {"color": INK},
    }
    figure.update_xaxes(**axis_style)
    figure.update_yaxes(**axis_style)
    return figure


def show_chart(figure):
    st.plotly_chart(style_figure(figure), width="stretch")


def horizontal_bars(data, x, y, color=INDIGO):
    figure = px.bar(data, x=x, y=y, orientation="h", color_discrete_sequence=[color])
    figure.update_traces(marker_line_color=color)
    figure.update_layout(yaxis={"categoryorder": "total ascending"})
    return figure


def format_number(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


# ----- Onglet 1 : vue d'ensemble ----- #


def render_overview(anime_df):
    top_left, top_right = st.columns(2, gap="large")

    with top_left:
        st.subheader("Statuts de visionnage")
        status_data = (
            anime_df["status"]
            .value_counts()
            .rename_axis("Statut")
            .reset_index(name="Nombre d'animes")
        )
        status_data["Statut"] = status_data["Statut"].map(STATUS_LABELS).fillna("Autre")
        status_figure = px.pie(
            status_data,
            names="Statut",
            values="Nombre d'animes",
            hole=0.5,
            color_discrete_sequence=CHART_COLORS,
        )
        status_figure.update_traces(
            marker_line_color=PAPER,
            marker_line_width=2,
            textfont={"color": INK},
            textinfo="none",
        )
        show_chart(status_figure)

    with top_right:
        st.subheader("Distribution des notes")
        score_data = build_score_distribution(anime_df)
        if int(score_data["Nombre d'animes"].sum()) == 0:
            st.info("Aucune note n'a encore été attribuée dans cette anime list.")
        else:
            score_figure = px.bar(
                score_data,
                x="Note",
                y="Nombre d'animes",
                category_orders={"Note": list(range(1, 11))},
                color_discrete_sequence=[INDIGO],
            )
            score_figure.update_traces(marker_line_color=INDIGO)
            show_chart(score_figure)

    bottom_left, bottom_right = st.columns(2, gap="large")

    with bottom_left:
        st.subheader("Genres les plus présents")
        genre_data = build_genre_counts(anime_df).head(15)
        if genre_data.empty:
            st.info("Aucune information de genre n'est disponible.")
        else:
            show_chart(horizontal_bars(genre_data, "Nombre d'animes", "Genre"))

    with bottom_right:
        st.subheader("Activité récente")
        st.caption(
            "Nombre d'entrées modifiées par mois, d'après la dernière mise à "
            "jour MAL de chaque entrée (ce n'est pas un historique de visionnage)."
        )
        activity_data = build_monthly_activity(anime_df)
        if activity_data.empty:
            st.info("Aucune date de mise à jour exploitable n'est disponible.")
        else:
            activity_figure = px.line(
                activity_data,
                x="Mois",
                y="Entrées modifiées",
                markers=True,
                color_discrete_sequence=[VERMILLION],
            )
            activity_figure.update_traces(
                line={"color": VERMILLION, "width": 3},
                marker={"color": INDIGO, "size": 8},
            )
            show_chart(activity_figure)


# ----- Onglet 2 : temps & backlog ----- #


def render_time(anime_df):
    st.subheader("Le temps passé devant des animes")
    watch_time = compute_watch_time(anime_df)
    if watch_time["seconds"] == 0:
        st.info("Aucun épisode vu avec une durée connue.")
    else:
        hours_column, days_column = st.columns(2)
        hours_column.metric("Heures de visionnage", format_number(watch_time["hours"]))
        days_column.metric(
            "Soit, en jours non-stop", format_number(watch_time["days"], 1)
        )

        st.markdown("**C'est l'équivalent de…**")
        equivalent_columns = st.columns(len(watch_time["equivalents"]))
        for column, (icon, label, count) in zip(
            equivalent_columns, watch_time["equivalents"], strict=True
        ):
            with column, st.container(border=True):
                st.markdown(
                    f"### {icon} {format_number(count, 0 if count >= 10 else 1)}"
                )
                st.caption(label)
        if watch_time["missing_duration"]:
            st.caption(
                f"{watch_time['missing_duration']} anime(s) sans durée d'épisode "
                "connue ne sont pas comptés."
            )

    st.divider()
    st.subheader("Ta pile de la honte")
    st.caption("Ce qu'il reste à voir dans les animes en cours, en pause et à voir.")
    backlog = estimate_backlog(anime_df)
    if backlog["entries"] == 0:
        st.success("Rien en attente : ta liste est à jour !")
        return

    entries_column, episodes_column, hours_column = st.columns(3)
    entries_column.metric("Animes en attente", backlog["entries"])
    episodes_column.metric(
        "Épisodes restants", format_number(backlog["remaining_episodes"])
    )
    hours_column.metric(
        "Heures restantes", format_number(backlog["remaining_seconds"] / 3600)
    )

    if backlog["remaining_episodes"]:
        pace = st.slider("Ton rythme (épisodes par jour)", 1, 24, 3)
        days = backlog["remaining_episodes"] / pace
        duration = f"**{format_number(days)} jours**"
        if days >= 365.25:
            duration += f", soit environ **{format_number(days / 365.25, 1)} ans**"
        st.markdown(f"À ce rythme, tu viendras à bout de ta liste en {duration}.")
    if backlog["unknown_entries"]:
        st.caption(
            f"{backlog['unknown_entries']} anime(s) au nombre d'épisodes inconnu "
            "(souvent encore en diffusion) ne sont pas comptés."
        )


# ----- Onglet 3 : toi vs la communauté ----- #


def render_community(anime_df):
    st.subheader("Indice d'originalité")
    st.caption("L'écart entre tes notes et la note moyenne des membres MAL.")
    gaps = build_score_gaps(anime_df)
    summary = summarize_score_gaps(gaps)
    if summary is None:
        st.info("Il faut des animes notés pour comparer tes goûts à ceux de MAL.")
    else:
        st.markdown(f"Verdict : **{summary['label']}**, {summary['description']}.")
        gap_column, bias_column, agreement_column = st.columns(3)
        gap_column.metric(
            "Écart moyen", f"{format_number(summary['mean_abs_gap'], 2)} pt"
        )
        bias_column.metric(
            "Tendance",
            f"{summary['mean_gap']:+.2f} pt".replace(".", ","),
            "plus généreux que MAL"
            if summary["mean_gap"] >= 0
            else "plus sévère que MAL",
            delta_color="off",
        )
        agreement_column.metric(
            "Accord à ±1 point", f"{format_number(summary['agreement_rate'])} %"
        )

        over_column, under_column = st.columns(2, gap="large")
        overrated = summary["most_overrated"]
        underrated = summary["most_underrated"]
        with over_column, st.container(border=True):
            st.markdown("**💖 Ton coup de cœur incompris**")
            st.markdown(f"### {overrated['Titre']}")
            st.caption(
                f"Toi : {overrated['Ma note']:.0f} · MAL : {overrated['Note MAL']:.2f}"
            )
        with under_column, st.container(border=True):
            st.markdown("**🧊 Le chouchou de MAL qui t'a laissé froid**")
            st.markdown(f"### {underrated['Titre']}")
            st.caption(
                f"Toi : {underrated['Ma note']:.0f} · "
                f"MAL : {underrated['Note MAL']:.2f}"
            )

        scatter = px.scatter(
            gaps,
            x="Note MAL",
            y="Ma note",
            hover_name="Titre",
            color="Écart",
            color_continuous_scale=[INDIGO, GRID, VERMILLION],
            color_continuous_midpoint=0,
        )
        scatter.add_shape(
            type="line",
            x0=1,
            y0=1,
            x1=10,
            y1=10,
            line={"color": INK, "dash": "dot", "width": 1},
        )
        scatter.update_traces(marker={"size": 9, "opacity": 0.8})
        st.caption(
            "Au-dessus de la diagonale : tu notes plus haut que MAL. "
            "En dessous : plus bas."
        )
        show_chart(scatter)

    st.divider()
    st.subheader("Score hipster")
    st.caption(
        "La popularité médiane (nombre de membres MAL) des animes que tu as "
        "commencés ou terminés."
    )
    hipster = compute_hipster_profile(anime_df)
    if hipster is None:
        st.info("Aucune donnée de popularité disponible.")
        return

    st.markdown(f"Tu es classé·e : **{hipster['persona']}** ({hipster['label']}).")
    median_column, niche_column, rare_column = st.columns(3)
    median_column.metric("Membres (médiane)", format_number(hipster["median_members"]))
    niche_column.metric(
        "Animes de niche",
        f"{format_number(hipster['niche_share'])} %",
        "moins de 100 000 membres",
        delta_color="off",
    )
    rare_column.metric(
        "Ta perle la plus rare",
        hipster["rarest"]["title"],
        f"{format_number(hipster['rarest']['members'])} membres",
        delta_color="off",
    )

    seen = anime_df[
        (anime_df["status"] != "plan_to_watch") & anime_df["members"].notna()
    ]
    strip = px.strip(
        seen.rename(columns={"members": "Membres MAL", "title": "Titre"}),
        x="Membres MAL",
        hover_name="Titre",
        log_x=True,
        color_discrete_sequence=[VERMILLION],
    )
    strip.add_vline(x=hipster["median_members"], line_dash="dot", line_color=INK)
    show_chart(strip)


# ----- Onglet 4 : goûts ----- #


def render_tastes(anime_df):
    drop_column, studio_column = st.columns(2, gap="large")

    with drop_column:
        st.subheader("Les genres que tu abandonnes")
        st.caption("Part d'animes abandonnés, pour les genres vus au moins 3 fois.")
        drops = build_drop_rate_by_genre(anime_df)
        drops = drops[drops["Abandonnés"] > 0].head(10)
        if drops.empty:
            st.success("Aucun abandon : tu vas toujours au bout des choses !")
        else:
            show_chart(
                horizontal_bars(drops, "Taux d'abandon (%)", "Genre", VERMILLION)
            )

    with studio_column:
        st.subheader("Tes studios fétiches")
        st.caption("Studios d'au moins 2 animes vus, avec ta note moyenne.")
        studios = build_studio_ranking(anime_df).head(10)
        if studios.empty:
            st.info("Pas assez d'informations sur les studios.")
        else:
            studio_figure = horizontal_bars(studios, "Animes", "Studio")
            studio_figure.update_traces(
                text=studios["Note moyenne"].map(
                    lambda score: "" if pd.isna(score) else f"★ {score:.1f}"
                ),
                textposition="inside",
                insidetextfont={"color": PAPER},
            )
            show_chart(studio_figure)

    st.subheader("Machine à remonter le temps")
    years = build_year_distribution(anime_df)
    if years.empty:
        st.info("Aucune année de diffusion disponible.")
        return
    decade = find_favorite_decade(anime_df)
    oldest = years.iloc[0]["Année"]
    first_column, decade_column = st.columns(2)
    first_column.metric("Ton anime le plus ancien date de", int(oldest))
    decade_column.metric("Ta décennie préférée", f"Années {decade}")
    year_figure = px.bar(
        years, x="Année", y="Nombre d'animes", color_discrete_sequence=[INDIGO]
    )
    year_figure.update_traces(marker_line_color=INDIGO)
    show_chart(year_figure)


# ----- Onglet 5 : archétype ----- #


def render_archetype(anime_df, username):
    archetype = build_archetype(anime_df)
    if archetype is None:
        st.info("Regarde quelques animes pour révéler ton archétype !")
        return

    _, card_column, _ = st.columns([1, 2, 1])
    with card_column, st.container(border=True):
        st.caption(f"CARTE D'IDENTITÉ ANIVIZ  ·  {username.upper()}")
        st.markdown(f"## {archetype['title']}")
        for trait in archetype["traits"]:
            st.markdown(f"- {trait[0].upper()}{trait[1:]}")
        watch_time = compute_watch_time(anime_df)
        hipster = compute_hipster_profile(anime_df)
        stats = st.columns(2)
        stats[0].metric("Jours de visionnage", format_number(watch_time["days"], 1))
        if hipster:
            stats[1].metric("Perle rare", hipster["rarest"]["title"])
    st.caption(
        "L'archétype combine ton genre favori, ton score hipster, ton indice "
        "d'originalité et ta décennie préférée."
    )


# ----- Page ----- #

st.caption("02  ·  VISUALISATIONS")
st.title("Visualisations de l'anime list")
username = require_username("Commencez par analyser un profil dans la page AniProfile.")
anime_df = load_anime_dataframe(username)
if anime_df.empty:
    st.info("Cette anime list ne contient pas encore d'entrée à visualiser.")
    st.stop()

st.caption(f"Analyse de l'anime list de {username}.")

overview_tab, time_tab, community_tab, tastes_tab, archetype_tab = st.tabs(
    [
        "📊 Vue d'ensemble",
        "⏱️ Temps & backlog",
        "🎭 Toi vs MAL",
        "🧭 Tes goûts",
        "🧬 Archétype",
    ]
)
with overview_tab:
    render_overview(anime_df)
with time_tab:
    render_time(anime_df)
with community_tab:
    render_community(anime_df)
with tastes_tab:
    render_tastes(anime_df)
with archetype_tab:
    render_archetype(anime_df, username)
