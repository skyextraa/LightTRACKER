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

## Dashboard tools
Ranks shows a synthetic leaderboard for six regions when integration is disabled. With production configuration it requests the active act and caches official top 50 results for five minutes per process. Ensure your Riot approval includes ranked and content APIs. Searchable profiles still require consent.

Agents and weapons follow the selected match window and map filter. Optional import fields are agent (text) and weaponKills (weapon names mapped to kill counts, excluding abilities). Recent form opens individual game details on player pages.

Session supports manual logs, a five-game demo replay, and owner-only Riot sync after login. Manual and demo logs persist in the current browser. Clear them before switching users. Synced sessions stay in memory and check for completed competitive matches started after session start every two minutes while visible (last 24 hours, five at a time). The session score uses up to 25 recent logged games and is provisional below 20. Demo replay uses 25 preceding sample games. Session totals do not refresh your public snapshot. Apply shared quotas before production use.

Windows launcher source is in windows/main.go. Build from the repository with Go using GOOS=windows GOARCH=amd64 go build -trimpath -ldflags="-s -w -H=windowsgui" -o KawaiStats.exe windows/main.go. It opens the hosted site using Edge app mode or the default browser and exits. It requires internet access. Start.cmd is the Python option for local hosting. Eco mode starts enabled for desktop launches unless previously changed. It hides decorative art and disables CSS animations.

## Private development test
Windows users with Python 3.11+ can run Test-Riot.cmd. On other systems install requirements.txt in a virtual environment and run python development.py. Use a fresh development key only in the hidden terminal prompt. Do not publish this server or forward its port. The key stays in process memory. Close the terminal to stop.

At http://127.0.0.1:8770/ enter your own Name#Tag to test ACCOUNT-V1. The browser receives only the confirmed Riot ID. Use Ranks for the active Act, regional leaderboard, RR and wins. The Act is cached for one hour and standings for five minutes. Other stats remain demo or local imports. No RSO or match endpoint is enabled by this launcher. Public deployment and the hosted Windows shortcut never use this prompt.

## Staged production access
1. After Riot grants production access to content and ranked endpoints, set RIOT_API_KEY in Vercel Production only and redeploy. Never use a development key. /act and /ladder work independently of sign-in and the profile database.
2. Add the RSO, session and database settings above for opt-in ACCOUNT-V1 profiles. A public lookup returns only the published Riot ID and selected region by default.
3. Only after VAL-MATCH-V1 approval set RIOT_MATCH_ACCESS=1 and redeploy. Players must explicitly opt into stats during sign-in. Re-publishing without stats removes previous match summaries.

### Combat score
Optional numeric acs is Average Combat Score per match. Riot match summaries divide the player score by rounds played. With complete ACS data, Kawai Score uses 30% round-weighted ACS (300 target), 30% hit placement, 20% openings and 20% consistency. A missing ACS anywhere in the window preserves the legacy 45/30/25 formula. A zero counts as a recorded score. Demo combat scores are simulated. Neither scoring version estimates rank.
