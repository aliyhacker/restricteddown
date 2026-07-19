# Telegram Restricted Media Saver

A lightweight Telegram UserBot built with **Telethon** that allows you to download media from replied messages, public/private Telegram links, and chat profile photos. Downloaded files are automatically saved to your device and forwarded to **Saved Messages**.

## Features

- Download media by replying to a message.
- Download media from `t.me` links.
- Download profile photos from chats using their chat ID.
- Automatically forward downloaded files to **Saved Messages**.
- Track download statistics with SQLite.
- Automatic file renaming to avoid duplicates.
- Lightweight and easy to use.

## Commands

### `.rsave`

Download media.

Examples:

```text
.rsave
```

Reply to a media message.

```text
.rsave https://t.me/username/123
```

Download media from a Telegram link.

```text
.rsave -1001234567890
```

Download all available profile photos from a chat.

---

### `.info`

Display download statistics.

---

### `.help`

Display a list of all available commands and their basic usage.

## Requirements

- Python 3.9+
- Telethon

Install dependencies:

```bash
pip install telethon
```

## Configuration

Edit the following values in the script:

```python
api_id = YOUR_API_ID
api_hash = "YOUR_API_HASH"
```

Get your API credentials from:

https://my.telegram.org

## Statistics

The bot stores download statistics in:

```text
download_stats.db
```
## Download Location

Downloaded files are saved to the directory specified by:

```python
DEST_DIR = "your_download_directory"
```

Change `DEST_DIR` in the source code to your preferred download location.

## Disclaimer

This project is intended for educational and personal use only.

Respect Telegram's Terms of Service and copyright laws.
Do not use this tool to distribute or download content without permission.

## License

MIT License

---

Made with ❤️ by **AliyHacker**
