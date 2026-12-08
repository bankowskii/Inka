# Inka · Beer Fairy PvP
Russian-language WoW Forever EU PvP dashboard.

## Activate hourly refresh and hosting
1. Create a client at https://develop.battle.net/access/clients .
2. Open https://github.com/bankowskii/Inka/settings/secrets/actions and add repository secrets BLIZZARD_CLIENT_ID and BLIZZARD_CLIENT_SECRET. Never commit credentials.
3. In https://github.com/bankowskii/Inka/settings/pages choose GitHub Actions as the Pages source.
4. In Actions run Hourly Blizzard and Wowhead refresh manually. The workflow is then scheduled at minute 17 of each hour (GitHub may delay runs).
5. Expected URL: https://bankowskii.github.io/Inka/

Official character endpoint is realmless with namespace profile-forever-eu. Item metadata uses static-forever-eu and Wowhead Forever tooltip JSON, which is an unofficial interface and may change. In-game changes are reflected after logout and after the provider refreshes. Missing responses are not fabricated; an unsuccessful full refresh preserves the last snapshot. Honor and marks remain manual. Aggregate PvP win rates, vendor coordinates, costs, and meta builds are research data, not hourly Blizzard data.
