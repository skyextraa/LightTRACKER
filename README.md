# KawaiStats

Post-match VALORANT training dashboard. Try Kumo#001 or Luna#EU without credentials. No game hooks or in-game scouting.

## Vercel
1. Import this GitHub repository in Vercel at its root with the Other preset. No build command or output directory override. Deploy the demo.
2. Attach a persistent Postgres database via Vercel Marketplace. Use DATABASE_URL or POSTGRES_URL with TLS and permission to create the profiles table. Keep preview databases separate.
3. Register with [Riot](https://developer.riotgames.com/docs/valorant) for production API and Riot Sign On approval. Register https://YOUR-DOMAIN/callback.
4. Set server-only environment variables RIOT_REDIRECT_URI (exact callback URL), RIOT_CLIENT_ID, RIOT_CLIENT_SECRET, RIOT_API_KEY and SESSION_SECRET (unique random value, e.g. generated with python -c "import secrets;print(secrets.token_urlsafe(48))"). Redeploy. Never put secrets in Git or the browser.
5. Test consent, region selection, callback, public search and deletion on the approved domain. Verify assigned request limits and Vercel timeout before opening to traffic. This prototype fetches details sequentially on sign-in and has no shared rate limiter. Failed sync leaves previous data unchanged.

Signing in publishes the Riot ID, region and selected match summaries until removed through the account menu. The server stores the PUUID for ownership and discards access tokens. Review the privacy notice and Riot requirements before public release. Local JSON imports stay in browser storage. Rank is the latest recorded match tier and peak is limited to selected games. Internal map names may differ from display names. Personal position compares overlapping windows of the player's own games. Scores are experimental.

## Local and desktop
Use Python 3.11+ and run `python -m pip install -r requirements.txt` followed by `python tracker.py` at http://127.0.0.1:8765 or `python desktop.py`. Windows users with Python Launcher can open Start.cmd. Set LIGHT_URL to your HTTPS deployment URL before launching desktop.py to use the hosted accounts. Local mode uses SQLite. Run `python -m unittest` with local settings.

## Player search
Search opens a new /player tab. The server calls Riot Account-V1 by Riot ID and uses the returned PUUID to fetch only a consented snapshot. Sign in again to refresh match stats. Demo links are separate and never replace missing live results. The server needs all settings above for real searches. Set up request limits on /profile in Vercel before public launch to protect the Riot API quota. The logo and favicon are in templates/logo.svg.

## Review links
Visit /privacy, /terms, /contact and /player?demo=0. Support uses the public GitHub issue tracker. Profile owners can verify with Riot for deletion without re-publishing. Review the policies and supply a private contact channel before launch. The repository slug and LIGHT_URL remain unchanged for compatibility.
