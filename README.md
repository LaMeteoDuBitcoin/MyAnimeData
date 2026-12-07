# AniViz - MyAnimeData

AniViz analyse l'anime list publique d'un utilisateur MyAnimeList et affiche des indicateurs de progression ainsi que des visualisations de ses notes, genres et activité.

## Installation

Le projet est géré avec [uv](https://docs.astral.sh/uv/). Les dépendances sont déclarées dans `pyproject.toml` et figées dans `uv.lock` :

```bash
uv sync
```

Sans uv, utilisez Python 3.10 ou plus récent et installez les dépendances de l'application avec pip :

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configurez un client ID de l'API MyAnimeList dans `.streamlit/secrets.toml`. Le fichier modèle peut être copié ainsi :

```bash
mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Remplacez ensuite la valeur d'exemple par le **Client ID** créé dans la configuration API de MyAnimeList. N'utilisez pas le **Client Secret** à la place du Client ID. Le fichier `secrets.toml` local est ignoré par Git.

## Lancement

```bash
uv run streamlit run app.py
```

Saisissez un nom d'utilisateur MAL public dans **AniProfile**. Les données sont conservées en cache pendant une heure; le bouton d'actualisation du profil recharge explicitement l'anime list. La page **AniViz** réutilise le cache et propose plusieurs onglets : vue d'ensemble, temps & backlog, comparaison avec la communauté MAL, goûts (genres abandonnés, studios, années) et archétype.

## Tests

Les tests utilisent des données fictives et des réponses HTTP simulées; ils ne contactent pas MyAnimeList.

```bash
uv run python -m unittest discover -s tests
```

## Qualité du code

Ruff et mypy font partie du groupe de dépendances `dev`, installé automatiquement par `uv sync` et `uv run`. Avant chaque commit :

```bash
uv run ruff format .   # mise en forme
uv run ruff check .    # lint (ajoutez --fix pour corriger automatiquement)
uv run mypy            # vérification des types
```

Ces vérifications, ainsi que les tests, sont aussi lancées automatiquement avant chaque commit grâce à [pre-commit](https://pre-commit.com/). Pour activer le hook dans votre clone :

```bash
uv run pre-commit install
```

Pour lancer tous les hooks manuellement : `uv run pre-commit run --all-files`.

La configuration des deux outils se trouve dans `pyproject.toml`. Si vous ajoutez une dépendance avec `uv add`, pensez à la reporter dans `requirements.txt`.
