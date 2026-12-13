# Discord Bot 🤖

A complete, ready-to-run Discord bot with **tickets, logging, moderation,
warnings, and welcome messages** — built with
[discord.py](https://discordpy.readthedocs.io/).

You don't need to be a programmer to set this up. Just follow the steps
below in order. It takes about 10 minutes.

---

## What it does

| Feature | Commands / behaviour |
| --- | --- |
| 🎟️ **Tickets** | `/ticket-panel` posts a button; clicking it opens a private channel only the user + staff can see, with a **Close** button that saves a transcript to your log channel. |
| 📝 **Logging** | Posts to a log channel on message delete/edit, member join/leave, ban/unban, kick, timeout, role changes, nickname changes, and channel create/delete/rename. |
| 🛡️ **Moderation** | `/ban` `/kick` `/timeout` `/untimeout` `/warn` `/warnings` `/clearwarnings` `/purge` `/slowmode` |
| 👋 **Welcome / Goodbye** | Automatic welcome and leave messages in a channel you choose. |
| ⚙️ **Config** | Set everything from inside Discord with `/config …` — no file editing or restart needed. |
| 🔧 **Utility** | `/ping` `/help` |

Warnings and ticket numbers are saved to small JSON files in a `data/`
folder, so they **survive restarts**.

---

## Step 1 — Install Python

You need **Python 3.11 or newer**. You already have it if `python --version`
in PowerShell prints `3.11` or higher. If not, download it from
<https://www.python.org/downloads/> and, during install, **tick
"Add Python to PATH"**.

## Step 2 — Create the bot in the Discord Developer Portal

1. Go to <https://discord.com/developers/applications> and click **New
   Application**. Give it a name (this becomes your bot's name).
2. In the left menu, click **Bot**.
3. Click **Reset Token**, then **Copy**. This is your **bot token** —
   keep it secret, it's like a password. You'll paste it in Step 4.
4. Scroll down to **Privileged Gateway Intents** and turn **ON**:
   - ✅ **SERVER MEMBERS INTENT**
   - ✅ **MESSAGE CONTENT INTENT**

   (The bot needs these for join/leave logging and message logging. It will
   refuse to start without them.)

## Step 3 — Invite the bot to your server

1. In the left menu, go to **OAuth2 → URL Generator**.
2. Under **Scopes**, tick **`bot`** and **`applications.commands`**.
3. Under **Bot Permissions**, tick at least:
   - Manage Channels, Manage Roles, Kick Members, Ban Members,
     Moderate Members, Manage Messages, Read Message History,
     View Channels, Send Messages, Embed Links, Attach Files.
   - *(Or just tick **Administrator** for simplicity while testing.)*
4. Copy the generated URL at the bottom, open it in your browser, pick your
   server, and click **Authorize**.

> **Important:** In your server, drag the bot's role **above** the roles of
> the people it needs to moderate (Server Settings → Roles). A bot can't
> ban/kick/timeout anyone whose highest role is above its own.

## Step 4 — Add your token

1. In this folder (`DiscordBot`), find the file **`.env.example`**.
2. Make a **copy** of it and name the copy **`.env`** (just `.env`, no
   other name). In PowerShell you can do this:

   ```powershell
   Copy-Item .env.example .env
   ```

3. Open `.env` in Notepad and paste your token after `DISCORD_TOKEN=`:

   ```
   DISCORD_TOKEN=your-token-here
   ```

4. *(Recommended)* Also paste your **server ID** after `GUILD_ID=`. This
   makes the slash commands appear **instantly**. To get it: in Discord,
   open **Settings → Advanced** and turn on **Developer Mode**, then
   right-click your server icon → **Copy Server ID**.

   Everything else in `.env` is optional — you can set it later from inside
   Discord with the `/config` commands.

## Step 5 — Install the dependencies

Open PowerShell in this folder and run:

```powershell
pip install -r requirements.txt
```

## Step 6 — Run the bot

```powershell
python bot.py
```

If it worked you'll see something like:

```
  YourBot#1234 is online and ready!
```

Leave this window open — the bot runs as long as it's open. Press
**Ctrl+C** to stop it.

---

## Step 7 — Finish setup inside Discord

In your server, run these (you need to be an admin):

```
/config log-channel      #your-log-channel
/config staff-role       @Staff
/config ticket-category  (pick a category for tickets)
/config welcome-channel  #welcome
```

Check it all with `/config show`, then post your ticket panel with
`/ticket-panel` in whatever channel you like.

That's it — you're done! Type `/help` in your server to see every command.

---

## Folder layout

```
DiscordBot/
├─ bot.py              ← main program; run this
├─ helpers.py          ← shared helpers (embeds, config lookup, logging)
├─ storage.py          ← saves settings / warnings / ticket numbers to JSON
├─ requirements.txt    ← the libraries to install
├─ .env.example        ← template for your token & settings (copy to .env)
├─ .env                ← YOUR secrets (you create this; never share it)
├─ cogs/               ← each feature in its own file
│  ├─ tickets.py
│  ├─ logging_cog.py
│  ├─ moderation.py
│  ├─ welcome.py
│  ├─ config_cog.py
│  └─ general.py
└─ data/               ← auto-created; holds settings.json, warnings.json, …
```

---

## Troubleshooting

- **"No bot token found."** — You skipped Step 4. Make sure the file is
  named exactly `.env` and has `DISCORD_TOKEN=` followed by your token.
- **"Required privileged intents are not enabled."** — Go back to Step 2.4
  and turn on both intents in the Developer Portal.
- **Slash commands don't show up** — If you didn't set `GUILD_ID`, global
  commands can take up to an hour to appear. Set `GUILD_ID` in `.env` and
  restart for instant commands. Also fully close and reopen Discord.
- **"I can't moderate that member — their role is higher than mine."** —
  Move the bot's role up in Server Settings → Roles.
- **Bot can't create ticket channels** — Give it the **Manage Channels**
  permission.

---

## Keeping it running 24/7 (optional)

While testing, just run `python bot.py` on your PC. To keep it online all
the time without leaving your PC on, host it for free/cheap on a service
like [Railway](https://railway.app), [Replit](https://replit.com), or a
small VPS. Upload every file **except `.env`**, and set `DISCORD_TOKEN`
(and the other values) as environment variables on the host instead.
