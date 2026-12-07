from collections import Counter
from typing import Any

import pandas as pd

STATUS_LABELS = {
    "watching": "En cours",
    "completed": "Terminés",
    "on_hold": "En pause",
    "dropped": "Abandonnés",
    "plan_to_watch": "À voir",
}

ANIME_COLUMNS = [
    "title",
    "status",
    "score",
    "episodes_watched",
    "updated_at",
    "genres",
    "mal_mean",
    "members",
    "num_episodes",
    "episode_duration",
    "season_year",
    "media_type",
    "studios",
    "picture_url",
]


def _named_items(items: Any) -> list[str]:
    return [
        item["name"]
        for item in (items or [])
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    ]


def _positive_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value > 0 else None


def build_anime_dataframe(entries: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for entry in entries:
        node = entry.get("node") or {}
        list_status = entry.get("list_status") or {}
        if not isinstance(node, dict) or not isinstance(list_status, dict):
            continue
        start_season = node.get("start_season")
        start_season = start_season if isinstance(start_season, dict) else {}
        main_picture = node.get("main_picture")
        main_picture = main_picture if isinstance(main_picture, dict) else {}

        rows.append(
            {
                "title": node.get("title") or "Sans titre",
                "status": list_status.get("status"),
                "score": list_status.get("score"),
                "episodes_watched": list_status.get("num_episodes_watched") or 0,
                "updated_at": list_status.get("updated_at"),
                "genres": _named_items(node.get("genres")),
                "mal_mean": _positive_number(node.get("mean")),
                "members": _positive_number(node.get("num_list_users")),
                "num_episodes": _positive_number(node.get("num_episodes")),
                "episode_duration": _positive_number(
                    node.get("average_episode_duration")
                ),
                "season_year": _positive_number(start_season.get("year")),
                "media_type": node.get("media_type"),
                "studios": _named_items(node.get("studios")),
                "picture_url": main_picture.get("large") or main_picture.get("medium"),
            }
        )
    return pd.DataFrame(rows, columns=ANIME_COLUMNS)


def summarize_anime_list(anime_df: pd.DataFrame) -> dict[str, Any]:
    scores = pd.to_numeric(anime_df["score"], errors="coerce")
    rated_scores = scores[scores.between(1, 10)]
    statuses = anime_df["status"].value_counts()
    completed = int(statuses.get("completed", 0))
    total = len(anime_df)

    return {
        "total_anime": total,
        "completed": completed,
        "episodes_watched": int(
            pd.to_numeric(anime_df["episodes_watched"], errors="coerce").fillna(0).sum()
        ),
        "average_score": float(rated_scores.mean()) if not rated_scores.empty else None,
        "rated_count": int(rated_scores.count()),
        "completion_percentage": (completed / total * 100) if total else 0.0,
        "status_counts": {
            STATUS_LABELS[status]: int(statuses.get(status, 0))
            for status in STATUS_LABELS
        },
    }


def build_score_distribution(anime_df: pd.DataFrame) -> pd.DataFrame:
    scores = pd.to_numeric(anime_df["score"], errors="coerce")
    scores = scores[scores.between(1, 10)].astype(int)
    counts = scores.value_counts().reindex(range(1, 11), fill_value=0)
    return counts.rename_axis("Note").reset_index(name="Nombre d'animes")


def build_genre_counts(anime_df: pd.DataFrame) -> pd.DataFrame:
    genres: Counter[str] = Counter(
        genre for anime_genres in anime_df["genres"] for genre in set(anime_genres)
    )
    ranked = sorted(genres.items(), key=lambda item: (-item[1], item[0]))
    return pd.DataFrame(ranked, columns=["Genre", "Nombre d'animes"])


def build_monthly_activity(anime_df: pd.DataFrame) -> pd.DataFrame:
    updated_at = pd.to_datetime(anime_df["updated_at"], errors="coerce", utc=True)
    months = updated_at.dt.tz_convert(None).dt.strftime("%Y-%m")
    counts = months.dropna().value_counts().sort_index()
    return counts.rename_axis("Mois").reset_index(name="Entrées modifiées")


# ----- Indicateurs ludiques ----- #

HOUR = 3600
WATCH_TIME_EQUIVALENTS = [
    ("✈️", "vols Paris–Tokyo", 14 * HOUR),
    ("🛌", "nuits de sommeil de 8 h", 8 * HOUR),
    ("💼", "semaines de travail de 35 h", 35 * HOUR),
    ("🎬", "films de 2 h", 2 * HOUR),
]
REMAINING_STATUSES = ("watching", "on_hold", "plan_to_watch")
HIPSTER_TIERS = [
    (1_000_000, "Grand public", "Sentinelle du grand public"),
    (400_000, "Populaire", "Radar à hits"),
    (100_000, "Connaisseur", "Fin palais"),
    (0, "Niche", "Archéologue de niche"),
]
CONTRARIAN_TIERS = [
    (0.75, "En phase", "en phase avec la communauté"),
    (1.5, "Indépendant", "à l'avis bien trempé"),
    (float("inf"), "Contrarien", "qui contredit volontiers MAL"),
]


def _seen(anime_df: pd.DataFrame) -> pd.DataFrame:
    return anime_df[anime_df["status"] != "plan_to_watch"]


def _rated(anime_df: pd.DataFrame) -> pd.DataFrame:
    scores = pd.to_numeric(anime_df["score"], errors="coerce")
    return anime_df.assign(score=scores)[scores.between(1, 10)]


def compute_watch_time(anime_df: pd.DataFrame) -> dict[str, Any]:
    episodes = pd.to_numeric(anime_df["episodes_watched"], errors="coerce").fillna(0)
    durations = pd.to_numeric(anime_df["episode_duration"], errors="coerce")
    watched = episodes > 0
    seconds = float((episodes * durations).fillna(0).sum())
    return {
        "seconds": seconds,
        "hours": seconds / HOUR,
        "days": seconds / (24 * HOUR),
        "missing_duration": int((watched & durations.isna()).sum()),
        "equivalents": [
            (icon, label, seconds / unit)
            for icon, label, unit in WATCH_TIME_EQUIVALENTS
        ],
    }


def estimate_backlog(anime_df: pd.DataFrame) -> dict[str, Any]:
    pending = anime_df[anime_df["status"].isin(REMAINING_STATUSES)]
    total_episodes = pd.to_numeric(pending["num_episodes"], errors="coerce")
    watched = pd.to_numeric(pending["episodes_watched"], errors="coerce").fillna(0)
    remaining = (total_episodes - watched).clip(lower=0)
    durations = pd.to_numeric(pending["episode_duration"], errors="coerce")
    return {
        "entries": len(pending),
        "remaining_episodes": int(remaining.fillna(0).sum()),
        "remaining_seconds": float((remaining * durations).fillna(0).sum()),
        "unknown_entries": int(total_episodes.isna().sum()),
    }


def build_score_gaps(anime_df: pd.DataFrame) -> pd.DataFrame:
    rated = _rated(anime_df)
    rated = rated[pd.to_numeric(rated["mal_mean"], errors="coerce").notna()]
    gaps = pd.DataFrame(
        {
            "Titre": rated["title"],
            "Ma note": rated["score"].astype(float),
            "Note MAL": rated["mal_mean"].astype(float),
        }
    )
    gaps["Écart"] = gaps["Ma note"] - gaps["Note MAL"]
    return gaps.sort_values("Écart", ascending=False).reset_index(drop=True)


def summarize_score_gaps(gaps: pd.DataFrame) -> dict[str, Any] | None:
    if gaps.empty:
        return None
    mean_abs_gap = float(gaps["Écart"].abs().mean())
    label, description = next(
        (label, description)
        for threshold, label, description in CONTRARIAN_TIERS
        if mean_abs_gap < threshold
    )
    return {
        "count": len(gaps),
        "mean_gap": float(gaps["Écart"].mean()),
        "mean_abs_gap": mean_abs_gap,
        "agreement_rate": float((gaps["Écart"].abs() <= 1).mean() * 100),
        "most_overrated": gaps.iloc[0].to_dict(),
        "most_underrated": gaps.iloc[-1].to_dict(),
        "label": label,
        "description": description,
    }


def compute_hipster_profile(anime_df: pd.DataFrame) -> dict[str, Any] | None:
    seen = _seen(anime_df)
    members = pd.to_numeric(seen["members"], errors="coerce")
    seen = seen.assign(members=members)[members.notna()]
    if seen.empty:
        return None
    median = float(seen["members"].median())
    label, persona = next(
        (label, persona)
        for threshold, label, persona in HIPSTER_TIERS
        if median >= threshold
    )
    ordered = seen.sort_values("members")
    return {
        "median_members": median,
        "niche_share": float((seen["members"] < 100_000).mean() * 100),
        "label": label,
        "persona": persona,
        "rarest": ordered.iloc[0][["title", "members"]].to_dict(),
        "most_popular": ordered.iloc[-1][["title", "members"]].to_dict(),
    }


def build_drop_rate_by_genre(
    anime_df: pd.DataFrame, min_entries: int = 3
) -> pd.DataFrame:
    columns = ["Genre", "Animes", "Abandonnés", "Taux d'abandon (%)"]
    exploded = _seen(anime_df)[["status", "genres"]].explode("genres").dropna()
    if exploded.empty:
        return pd.DataFrame(columns=columns)
    grouped = exploded.groupby("genres")["status"].agg(
        Animes="size", Abandonnés=lambda statuses: int((statuses == "dropped").sum())
    )
    grouped = grouped[grouped["Animes"] >= min_entries]
    grouped["Taux d'abandon (%)"] = grouped["Abandonnés"] / grouped["Animes"] * 100
    grouped = grouped.rename_axis("Genre").reset_index()
    return grouped.sort_values(
        ["Taux d'abandon (%)", "Animes"], ascending=[False, False]
    ).reset_index(drop=True)[columns]


def build_year_distribution(anime_df: pd.DataFrame) -> pd.DataFrame:
    years = pd.to_numeric(_seen(anime_df)["season_year"], errors="coerce").dropna()
    counts = years.astype(int).value_counts().sort_index()
    return counts.rename_axis("Année").reset_index(name="Nombre d'animes")


def find_favorite_decade(anime_df: pd.DataFrame) -> int | None:
    years = build_year_distribution(anime_df)
    if years.empty:
        return None
    decades = years.groupby(years["Année"] // 10 * 10)["Nombre d'animes"].sum()
    return int(decades.index[int(decades.argmax())])


def build_studio_ranking(anime_df: pd.DataFrame, min_entries: int = 2) -> pd.DataFrame:
    columns = ["Studio", "Animes", "Note moyenne"]
    seen = _seen(anime_df)
    scores = pd.to_numeric(seen["score"], errors="coerce")
    seen = seen.assign(score=scores.where(scores.between(1, 10)))
    exploded = seen[["studios", "score"]].explode("studios").dropna(subset=["studios"])
    if exploded.empty:
        return pd.DataFrame(columns=columns)
    grouped = exploded.groupby("studios").agg(
        Animes=("score", "size"), **{"Note moyenne": ("score", "mean")}
    )
    grouped = grouped[grouped["Animes"] >= min_entries]
    grouped = grouped.rename_axis("Studio").reset_index()
    return grouped.sort_values(
        ["Animes", "Note moyenne"], ascending=[False, False]
    ).reset_index(drop=True)[columns]


def build_archetype(anime_df: pd.DataFrame) -> dict[str, Any] | None:
    seen = _seen(anime_df)
    if seen.empty:
        return None
    genres = build_genre_counts(seen)
    hipster = compute_hipster_profile(anime_df)
    gaps = summarize_score_gaps(build_score_gaps(anime_df))
    decade = find_favorite_decade(anime_df)

    persona = hipster["persona"] if hipster else "Voyageur·se de l'anime"
    favorite_genre = genres.iloc[0]["Genre"] if not genres.empty else None
    title = f"{persona} · {favorite_genre}" if favorite_genre else persona

    traits = []
    if favorite_genre:
        traits.append(f"spécialité **{favorite_genre}**")
    if gaps:
        traits.append(gaps["description"])
    if decade is not None:
        traits.append(f"cœur dans les **années {decade}**")
    return {"title": title, "traits": traits}
