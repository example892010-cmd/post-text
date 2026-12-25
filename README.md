# ANIFLIX Post Maker Bot

A Telegram photo + formatted-caption post maker. Uses **SQLite only**. No MongoDB, MongoDB URL, or external database is required.

## Features

- Save multiple reusable caption templates.
- Store Telegram message formatting and embedded hyperlinks as HTML.
- Preserve link text and link destinations when generating a post.
- Replace only: `{title}`, `{season}`, `{episode}`, `{genre}`, `{audio}`, `{quality}`.
- Send an anime photo with a caption containing the six details.
- Preview the photo + generated caption before publishing.
- Publish to a configured Telegram channel.
- Owner-only controls.

## Important: how to save a template

1. Open the bot in a private chat and send `/start`.
2. Send `/newtemplate AnimeTemplate`.
3. In your next message, send the complete template with Telegram formatting and embedded links already applied.
4. The bot saves the message's Telegram entities as HTML. Hyperlink text and destinations are retained.
5. Use `/templates` to list templates and `/usetemplate AnimeTemplate` to select one.

Use these exact placeholders:

- `{title}`
- `{season}`
- `{episode}`
- `{genre}`
- `{audio}`
- `{quality}`

Any other text, emoji, line break, or embedded link is kept as part of the template. The bot does not create or rewrite your embedded links.

## Creating a post

Select a template, then send a photo with a caption like:

```text
Title: Example Anime
Season: Season 01
Episode: 01 - 08
Genre: Action, Fantasy
Audio: Tamil
Quality: 480p, 720p, 1080p
```

The bot replaces the six placeholders and shows a preview. Tap **Publish to channel** to publish.

Accepted label alternatives:
- Season: `Season` or `Complete`
- Episode: `Episode`, `Episodes`, or `Ep`
- Audio: `Audio`, `Language`, or `Lang`
- Quality: `Quality` or `Resolution`

## Channel setup

1. Add the bot to your channel as an administrator.
2. Give it permission to post messages.
3. In the bot's private chat, use `/setchannel @YourChannelUsername`.
   - For a private channel, use its numeric `-100...` chat ID.

## Commands

- `/start` - instructions
- `/newtemplate NAME` - save or replace a template
- `/templates` - list saved templates
- `/usetemplate NAME` - select a template
- `/setchannel @channel` - set publishing destination
- `/cancel` - cancel the current operation

## Deploy on Render Free

1. Upload this repository to GitHub.
2. In Render, create a **New Web Service** and connect the repository.
3. Select the **Free** instance type.
4. Build command: `pip install -r requirements.txt`
5. Start command: `python main.py`
6. Add environment variables:
   - `BOT_TOKEN` = token from BotFather
   - `OWNER_ID` = your numeric Telegram user ID
   - `CHANNEL_ID` = optional; can be configured later with `/setchannel`
7. Deploy.

The service exposes `/` on Render's assigned port for health checks and runs Telegram long polling. Render Free services can sleep after inactivity; an external uptime monitor can ping the service URL, but free-tier availability and persistence are not guaranteed.

## SQLite persistence warning

SQLite is stored at `data/post_maker.sqlite3`. Some free hosting services use ephemeral filesystems, so the database may reset after a redeploy, restart, or instance replacement unless persistent disk storage is available. Keep a backup of your templates. No MongoDB is used.

## Limitations

- Telegram photo captions have a 1024-character limit after formatting.
- The bot requires a photo caption containing all six fields; it does not perform AI/OCR extraction.
- Template links must be embedded in the template message before saving.
- The bot must be an administrator in the destination channel to publish.
