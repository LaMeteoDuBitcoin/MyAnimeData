import unittest

import pandas as pd

from services.analytics import (
    build_anime_dataframe,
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
    summarize_anime_list,
    summarize_score_gaps,
)


class AnimeAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.entries = [
            {
                "node": {
                    "title": "First Anime",
                    "genres": [{"name": "Action"}, {"name": "Drama"}],
                },
                "list_status": {
                    "status": "completed",
                    "score": 8,
                    "num_episodes_watched": 12,
                    "updated_at": "2025-01-15T12:00:00+00:00",
                },
            },
            {
                "node": {
                    "title": "Second Anime",
                    "genres": [{"name": "Action"}],
                },
                "list_status": {
                    "status": "watching",
                    "score": 10,
                    "num_episodes_watched": 3,
                    "updated_at": "2025-01-20T12:00:00+00:00",
                },
            },
            {
                "node": {"title": "Third Anime", "genres": []},
                "list_status": {
                    "status": "plan_to_watch",
                    "score": 0,
                    "num_episodes_watched": 0,
                    "updated_at": "2025-02-02T12:00:00+00:00",
                },
            },
        ]
        self.anime_df = build_anime_dataframe(self.entries)

    def test_summary_excludes_unscored_titles(self):
        summary = summarize_anime_list(self.anime_df)

        self.assertEqual(summary["total_anime"], 3)
        self.assertEqual(summary["completed"], 1)
        self.assertEqual(summary["episodes_watched"], 15)
        self.assertEqual(summary["average_score"], 9.0)
        self.assertEqual(summary["rated_count"], 2)
        self.assertAlmostEqual(summary["completion_percentage"], 100 / 3)
        self.assertEqual(summary["status_counts"]["À voir"], 1)

    def test_chart_data_counts_scores_genres_and_months(self):
        score_data = build_score_distribution(self.anime_df)
        genre_data = build_genre_counts(self.anime_df).set_index("Genre")
        activity_data = build_monthly_activity(self.anime_df).set_index("Mois")

        self.assertEqual(len(score_data), 10)
        self.assertEqual(score_data.loc[7, "Nombre d'animes"], 1)
        self.assertEqual(genre_data.loc["Action", "Nombre d'animes"], 2)
        self.assertEqual(activity_data.loc["2025-01", "Entrées modifiées"], 2)
        self.assertEqual(activity_data.loc["2025-02", "Entrées modifiées"], 1)

    def test_empty_list_returns_empty_chart_data(self):
        empty_df = build_anime_dataframe([])

        self.assertIsNone(summarize_anime_list(empty_df)["average_score"])
        self.assertTrue(build_genre_counts(empty_df).empty)
        self.assertTrue(build_monthly_activity(empty_df).empty)


def make_entry(title, status, score, watched, genres, **node_fields):
    return {
        "node": {
            "title": title,
            "genres": [{"name": genre} for genre in genres],
            **node_fields,
        },
        "list_status": {
            "status": status,
            "score": score,
            "num_episodes_watched": watched,
        },
    }


class FunIndicatorTests(unittest.TestCase):
    def setUp(self):
        self.anime_df = build_anime_dataframe(
            [
                make_entry(
                    "Hit",
                    "completed",
                    9,
                    12,
                    ["Action", "Drama"],
                    mean=8.0,
                    num_list_users=2_000_000,
                    num_episodes=12,
                    average_episode_duration=1440,
                    start_season={"year": 2012},
                    studios=[{"name": "Bones"}],
                    main_picture={"medium": "m.jpg", "large": "l.jpg"},
                ),
                make_entry(
                    "Pépite",
                    "completed",
                    6,
                    24,
                    ["Action"],
                    mean=8.5,
                    num_list_users=50_000,
                    num_episodes=24,
                    average_episode_duration=1500,
                    start_season={"year": 1998},
                    studios=[{"name": "Bones"}],
                ),
                make_entry(
                    "Flop",
                    "dropped",
                    0,
                    2,
                    ["Action"],
                    mean=6.0,
                    num_list_users=300_000,
                    num_episodes=12,
                    average_episode_duration=1440,
                    start_season={"year": 2015},
                    studios=[{"name": "Bones"}, {"name": "MAPPA"}],
                ),
                make_entry(
                    "En cours",
                    "watching",
                    0,
                    4,
                    ["Drama"],
                    num_list_users=150_000,
                    num_episodes=10,
                    average_episode_duration=1200,
                    start_season={"year": 2019},
                ),
                make_entry(
                    "Un jour",
                    "plan_to_watch",
                    0,
                    0,
                    ["Action"],
                    num_list_users=10,
                    num_episodes=0,
                    average_episode_duration=1200,
                ),
            ]
        )

    def test_dataframe_parses_extra_fields(self):
        first = self.anime_df.iloc[0]
        self.assertEqual(first["mal_mean"], 8.0)
        self.assertEqual(first["season_year"], 2012)
        self.assertEqual(first["studios"], ["Bones"])
        self.assertEqual(first["picture_url"], "l.jpg")
        self.assertTrue(pd.isna(self.anime_df.iloc[4]["num_episodes"]))

    def test_watch_time_and_backlog(self):
        watch_time = compute_watch_time(self.anime_df)
        expected = 12 * 1440 + 24 * 1500 + 2 * 1440 + 4 * 1200
        self.assertEqual(watch_time["seconds"], expected)
        self.assertEqual(watch_time["missing_duration"], 0)

        backlog = estimate_backlog(self.anime_df)
        self.assertEqual(backlog["entries"], 2)
        self.assertEqual(backlog["remaining_episodes"], 6)
        self.assertEqual(backlog["remaining_seconds"], 6 * 1200)
        self.assertEqual(backlog["unknown_entries"], 1)

    def test_score_gaps_compare_with_community(self):
        gaps = build_score_gaps(self.anime_df)
        self.assertEqual(list(gaps["Titre"]), ["Hit", "Pépite"])
        summary = summarize_score_gaps(gaps)
        assert summary is not None
        self.assertEqual(summary["most_overrated"]["Titre"], "Hit")
        self.assertEqual(summary["most_underrated"]["Titre"], "Pépite")
        self.assertAlmostEqual(summary["mean_abs_gap"], 1.75)
        self.assertEqual(summary["label"], "Contrarien")
        self.assertEqual(summary["agreement_rate"], 50.0)

    def test_hipster_profile_ignores_plan_to_watch(self):
        profile = compute_hipster_profile(self.anime_df)
        assert profile is not None
        self.assertEqual(profile["median_members"], 225_000)
        self.assertEqual(profile["label"], "Connaisseur")
        self.assertEqual(profile["rarest"]["title"], "Pépite")
        self.assertEqual(profile["most_popular"]["title"], "Hit")

    def test_drop_rate_studios_and_years(self):
        drops = build_drop_rate_by_genre(self.anime_df, min_entries=2).set_index(
            "Genre"
        )
        self.assertAlmostEqual(drops.loc["Action", "Taux d'abandon (%)"], 100 / 3)
        self.assertEqual(drops.loc["Drama", "Abandonnés"], 0)

        studios = build_studio_ranking(self.anime_df).set_index("Studio")
        self.assertEqual(list(studios.index), ["Bones"])
        self.assertEqual(studios.loc["Bones", "Animes"], 3)
        self.assertEqual(studios.loc["Bones", "Note moyenne"], 7.5)

        years = build_year_distribution(self.anime_df)
        self.assertEqual(list(years["Année"]), [1998, 2012, 2015, 2019])
        self.assertEqual(find_favorite_decade(self.anime_df), 2010)

    def test_archetype_combines_indicators(self):
        archetype = build_archetype(self.anime_df)
        assert archetype is not None
        self.assertEqual(archetype["title"], "Fin palais · Action")
        self.assertEqual(len(archetype["traits"]), 3)

    def test_empty_list_has_no_fun_indicators(self):
        empty_df = build_anime_dataframe([])
        self.assertEqual(compute_watch_time(empty_df)["seconds"], 0)
        self.assertIsNone(summarize_score_gaps(build_score_gaps(empty_df)))
        self.assertIsNone(compute_hipster_profile(empty_df))
        self.assertTrue(build_drop_rate_by_genre(empty_df).empty)
        self.assertTrue(build_studio_ranking(empty_df).empty)
        self.assertIsNone(find_favorite_decade(empty_df))
        self.assertIsNone(build_archetype(empty_df))


if __name__ == "__main__":
    unittest.main()
