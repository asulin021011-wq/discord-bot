# Hosting the bot 24/7 on Railway (free to start)

This runs your bot on a cloud server so it stays online even when your PC is
off. It takes ~15 minutes. You'll need a **GitHub** account (free) and a
**Railway** account (free to start; a small bot like this is very cheap —
roughly $5/month after the free trial credit).

> ⚠️ **Never upload your `.env` file anywhere.** Your token goes straight
> into Railway's dashboard instead. The `.gitignore` already blocks `.env`,
> but when uploading by hand, just don't include it.

---

## Part 1 — Put the code on GitHub (no coding needed)

1. Go to <https://github.com/signup> and create a free account (skip if you
   have one).
2. Go to <https://github.com/new> to create a repository:
   - **Repository name:** `discord-bot`
   - Choose **Private**.
   - Click **Create repository**.
3. On the new repo page, click **uploading an existing file** (the link in
   "Quick setup").
4. Open your `C:\Users\ASULI\DiscordBot` folder in File Explorer and drag
   these in — **but NOT the `.env` file and NOT the `data` folder**:
   - `bot.py`, `helpers.py`, `storage.py`
   - `requirements.txt`, `Procfile`, `.python-version`
   - `.gitignore`, `.env.example`, `README.md`
   - the whole **`cogs`** folder
5. Click **Commit changes**.

## Part 2 — Deploy on Railway

1. Go to <https://railway.com> and click **Login → Login with GitHub**.
   Authorize it.
2. Click **New Project → Deploy from GitHub repo**, and pick your
   `discord-bot` repo. (If asked, give Railway access to the repo.)
3. Railway starts building it automatically. Let it finish once.

## Part 3 — Add your token and settings (Variables)

1. Click your service → the **Variables** tab → **New Variable**.
2. Add these (click **New Variable** for each). Use the same IDs from your
   `.env`:
   - `DISCORD_TOKEN` = your bot token
   - `GUILD_ID` = your server ID
   - `STAFF_ROLE_ID` = your staff role ID
   - `LOG_CHANNEL_ID` = your log channel ID
   - `TICKET_CATEGORY_ID` = your ticket category ID
   - `TICKET_LOG_CHANNEL_ID` = your ticket-log channel ID (if you set one)
   - `WELCOME_CHANNEL_ID` = your welcome channel ID
   - `DATA_DIR` = `/data`
3. Railway will redeploy automatically after you add variables.

## Part 4 — Make saved data persist (warnings, ticket numbers)

1. In your service, click **Settings** (or right-click the service) →
   **+ Volume** (sometimes under "Add Volume").
2. Set the **Mount path** to exactly `/data`.
3. Save. This keeps warnings/tickets/settings even across redeploys.

## Part 5 — Check it's alive, and turn off your PC copy

1. Open the **Deployments / Logs** tab. You should see:
   ```
   Logged in as The Apex Shop#5502
   Synced 14 slash commands to server ...
   ```
2. **Important:** stop the bot running on your PC now, so you don't have two
   copies fighting each other. Close the window running `python bot.py`
   (or it's fine to just leave your PC — but don't run both long-term).
3. Done! Your bot is now hosted 24/7. 🎉

---

## Updating the bot later

Whenever you change the code, upload the changed files to the same GitHub
repo (repo page → **Add file → Upload files**). Railway auto-redeploys
within a minute.

## Notes

- Railway gives a small free trial credit. After it runs out, the bot needs
  the Hobby plan (~$5/month). A bot this size uses only a fraction of that.
- Your token lives **only** in Railway's Variables — never in the code or
  GitHub. If it ever leaks, reset it in the Developer Portal and update the
  `DISCORD_TOKEN` variable.
