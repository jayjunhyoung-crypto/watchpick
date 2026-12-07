# WatchPick

Personal movie and series finder for Netflix, Prime Video, Disney+ and HBO in Singapore.

- Lists, posters, ratings, runtime and trailers from TMDB
- Netflix Top 10 for Global, Korea, Singapore and US, refreshed every Wednesday by GitHub Actions (`scripts/update_top10.py`)
- English by default, Korean with the button at the top right

API keys are entered in the app's Settings and stay in the browser. The weekly job reads the TMDB key from the `TMDB_KEY` repository secret.

This product uses the TMDB API but is not endorsed or certified by TMDB.
