#!/usr/bin/env python3
"""
MLB.tv Free Game of the Day → Email Alert
Checks if the San Francisco Giants are today's MLB.tv free game.
Sends an email via Gmail SMTP if they are.
"""

import json
import os
import smtplib
import sys
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests

# --- Config ---
TEAM_NAME = "San Francisco Giants"
TEAM_ID = 137  # MLB Stats API team ID for SF Giants
MLB_SCHEDULE_URL = "https://statsapi.mlb.com/api/v1/schedule"

# Environment variables (set in GitHub Actions secrets)
GMAIL_ADDRESS = os.environ.get("GMAIL_ADDRESS", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")
NOTIFY_EMAIL = os.environ.get("NOTIFY_EMAIL", GMAIL_ADDRESS)  # defaults to sender


def get_todays_schedule() -> dict:
    """Fetch today's MLB schedule with broadcast data."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    params = {
        "sportId": 1,
        "date": today,
        "hydrate": "broadcasts(all),probablePitcher,team,flags",
    }
    resp = requests.get(MLB_SCHEDULE_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def find_free_giants_game(schedule: dict) -> dict | None:
    """
    Walk the schedule JSON looking for a Giants game flagged as MLB.tv free.

    The broadcast data contains entries with type "FM" (free/mlbtv) or
    the name/callSign may reference "FREE". We check multiple signals:
    1. game.content.media.freeGame flag
    2. broadcasts with type "FM" or name containing "free"
    3. The national_broadcasts field from the python wrapper includes
       "MLB.tv Free Game" — we replicate that check on raw JSON.
    """
    for date_entry in schedule.get("dates", []):
        for game in date_entry.get("games", []):
            teams = game.get("teams", {})
            away = teams.get("away", {}).get("team", {})
            home = teams.get("home", {}).get("team", {})

            # Is this a Giants game?
            giants_playing = away.get("id") == TEAM_ID or home.get("id") == TEAM_ID
            if not giants_playing:
                continue

            # Check for free game indicators in broadcasts
            broadcasts = game.get("broadcasts", [])
            is_free = False

            for bc in broadcasts:
                bc_type = (bc.get("type") or "").upper()
                bc_name = (bc.get("name") or "").upper()
                bc_call = (bc.get("callSign") or "").upper()

                if bc_type == "FM":
                    is_free = True
                    break
                if "FREE" in bc_name or "FREE" in bc_call:
                    is_free = True
                    break

            # Also check the content.media path for freeGame flag
            content = game.get("content", {})
            media = content.get("media", {})
            if media.get("freeGame", False):
                is_free = True

            # Check gameUtils/flags path
            flags = game.get("flags", {})
            if flags.get("freeGame", False):
                is_free = True

            if is_free:
                return _build_game_info(game, away, home)

    return None


def _build_game_info(game: dict, away: dict, home: dict) -> dict:
    """Extract useful game details into a clean dict."""
    game_dt = game.get("gameDate", "")
    status = game.get("status", {}).get("detailedState", "Scheduled")
    venue = game.get("venue", {}).get("name", "Unknown")

    # Probable pitchers
    away_pitcher = (
        game.get("teams", {})
        .get("away", {})
        .get("probablePitcher", {})
        .get("fullName", "TBD")
    )
    home_pitcher = (
        game.get("teams", {})
        .get("home", {})
        .get("probablePitcher", {})
        .get("fullName", "TBD")
    )

    return {
        "game_id": game.get("gamePk"),
        "game_datetime": game_dt,
        "status": status,
        "away_team": away.get("name", "Unknown"),
        "home_team": home.get("name", "Unknown"),
        "venue": venue,
        "away_pitcher": away_pitcher,
        "home_pitcher": home_pitcher,
    }


def send_email(game_info: dict) -> None:
    """Send a Gmail notification about the free game."""
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        print("ERROR: Gmail credentials not configured. Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD.")
        sys.exit(1)

    # Parse game time for display
    try:
        game_dt = datetime.fromisoformat(game_info["game_datetime"].replace("Z", "+00:00"))
        # Convert to CT for display
        from zoneinfo import ZoneInfo
        game_ct = game_dt.astimezone(ZoneInfo("America/Chicago"))
        time_str = game_ct.strftime("%I:%M %p CT")
        date_str = game_ct.strftime("%A, %B %d")
    except Exception:
        time_str = game_info["game_datetime"]
        date_str = "Today"

    subject = f"FREE on MLB.tv: {game_info['away_team']} @ {game_info['home_team']}"

    body_text = (
        f"The Giants are the MLB.tv Free Game of the Day.\n\n"
        f"{game_info['away_team']} @ {game_info['home_team']}\n"
        f"{date_str} — {time_str}\n"
        f"{game_info['venue']}\n\n"
        f"Pitchers: {game_info['away_pitcher']} vs {game_info['home_pitcher']}\n\n"
        f"Watch free: https://www.mlb.com/tv\n"
        f"Gameday: https://www.mlb.com/gameday/{game_info['game_id']}"
    )

    body_html = f"""
    <div style="font-family: -apple-system, sans-serif; max-width: 480px; margin: 0 auto;">
        <div style="background: #FD5A1E; color: white; padding: 16px 20px; border-radius: 8px 8px 0 0;">
            <h2 style="margin: 0; font-size: 18px;">FREE Game on MLB.tv</h2>
        </div>
        <div style="background: #1a1a1a; color: #e0e0e0; padding: 20px; border-radius: 0 0 8px 8px;">
            <p style="font-size: 20px; font-weight: 600; margin: 0 0 4px 0;">
                {game_info['away_team']} @ {game_info['home_team']}
            </p>
            <p style="color: #aaa; margin: 0 0 16px 0;">{date_str} — {time_str} | {game_info['venue']}</p>
            <p style="margin: 0 0 16px 0;">
                <strong>Pitchers:</strong> {game_info['away_pitcher']} vs {game_info['home_pitcher']}
            </p>
            <a href="https://www.mlb.com/tv" style="display: inline-block; background: #FD5A1E; color: white; padding: 10px 24px; border-radius: 6px; text-decoration: none; font-weight: 600;">Watch Free</a>
            <span style="margin-left: 12px;">
                <a href="https://www.mlb.com/gameday/{game_info['game_id']}" style="color: #FD5A1E; text-decoration: none;">Gameday</a>
            </span>
        </div>
    </div>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = NOTIFY_EMAIL
    msg.attach(MIMEText(body_text, "plain"))
    msg.attach(MIMEText(body_html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.send_message(msg)

    print(f"Email sent to {NOTIFY_EMAIL}: {subject}")


def main():
    print(f"Checking MLB.tv free game for {TEAM_NAME}...")
    schedule = get_todays_schedule()

    game_info = find_free_giants_game(schedule)

    if game_info:
        print(f"MATCH: {game_info['away_team']} @ {game_info['home_team']}")
        print(json.dumps(game_info, indent=2))
        send_email(game_info)
    else:
        print("No free Giants game today.")


if __name__ == "__main__":
    main()
