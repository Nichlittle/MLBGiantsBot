# MLB.tv Free Game Alert — SF Giants

Checks if the San Francisco Giants are MLB.tv's Free Game of the Day. Sends a formatted email alert when they are. Runs daily via GitHub Actions (free, zero infrastructure).

## Setup

### 1. Gmail App Password

You need a Gmail App Password (not your regular password). Go to:

**Google Account → Security → 2-Step Verification → App passwords**

Generate one for "Mail." Save it.

### 2. Create the GitHub Repo

```bash
gh repo create mlb-free-game-bot --private --clone
cd mlb-free-game-bot
# Copy all project files into this directory
git add -A && git commit -m "initial" && git push
```

### 3. Add Secrets

In your repo: **Settings → Secrets and variables → Actions → New repository secret**

| Secret | Value |
|---|---|
| `GMAIL_ADDRESS` | Your Gmail address (sender) |
| `GMAIL_APP_PASSWORD` | The app password from step 1 |
| `NOTIFY_EMAIL` | Where to send alerts (defaults to `GMAIL_ADDRESS` if not set) |

### 4. Test It

Go to **Actions → MLB.tv Free Game Check → Run workflow** to trigger manually. Check the run log to confirm it hits the API correctly. You'll only get an email if the Giants happen to be the free game that day.

## How It Works

1. Cron fires daily at 8:00 AM CT (13:00 UTC)
2. Hits `statsapi.mlb.com/api/v1/schedule` with broadcast hydration
3. Scans for Giants games with free-game broadcast flags (`type: FM`, `freeGame: true`, or `FREE` in broadcast name)
4. If found, sends a formatted email with matchup, pitchers, game time, and direct links to MLB.tv and Gameday

## Customization

**Different team:** Change `TEAM_NAME` and `TEAM_ID` in `check_free_game.py`. Team IDs are at `https://statsapi.mlb.com/api/v1/teams?sportId=1`.

**Different schedule:** Edit the cron in `.github/workflows/check_free_game.yml`. Format: `minute hour * * *` in UTC.

**Different timezone in emails:** Change `America/Chicago` in the `send_email` function to your preferred `ZoneInfo` timezone string.

## Local Testing

```bash
export GMAIL_ADDRESS="you@gmail.com"
export GMAIL_APP_PASSWORD="your-app-password"
python check_free_game.py
```

## Notes

- The MLB Stats API is free and unauthenticated. No API key needed.
- GitHub Actions free tier includes 2,000 minutes/month. This job uses about 1 minute/day.
- The free game is typically announced day-of, so morning checks catch it reliably.
- During the offseason (Nov-March), the script runs but finds no games. No email sent, no errors.
