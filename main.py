# by @AliyHacker
# Telegram restricted media saver
import os
import re
import sqlite3
import pathlib
from datetime import datetime
from telethon import TelegramClient, events
from telethon.errors import (UsernameNotOccupiedError, UsernameInvalidError,
                             ChannelPrivateError, ChannelInvalidError)
from telethon.tl.types import MessageMediaPhoto, MessageMediaDocument
from telethon.tl.types import Channel, Chat, User

api_id = 10953300
api_hash = '9c24426e5d6fa1d441913e3906627f87'
session_name = 'downloader'

DEST_DIR = "/storage/emulated/0/Download/TelegramSaver"
URL_RE = re.compile(r'https?://t\.me/([^\s/]+)(?:/(\d+))?|https?://t\.me/c/(\d+)/(\d+)', flags=re.IGNORECASE)

client = TelegramClient(session_name, api_id, api_hash)

def init_database():
    conn = sqlite3.connect('download_stats.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS download_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            chat_title TEXT,
            download_count INTEGER DEFAULT 0,
            last_download TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def update_download_stats(chat_id, chat_title):
    conn = sqlite3.connect('download_stats.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM download_stats WHERE chat_id = ?', (chat_id,))
    existing = cursor.fetchone()
    
    if existing:
        cursor.execute('''
            UPDATE download_stats 
            SET download_count = download_count + 1, last_download = CURRENT_TIMESTAMP
            WHERE chat_id = ?
        ''', (chat_id,))
    else:
        cursor.execute('''
            INSERT INTO download_stats (chat_id, chat_title, download_count)
            VALUES (?, ?, 1)
        ''', (chat_id, chat_title))
    
    conn.commit()
    conn.close()

def get_download_stats():
    conn = sqlite3.connect('download_stats.db')
    cursor = conn.cursor()
    cursor.execute('SELECT chat_title, download_count, last_download FROM download_stats ORDER BY download_count DESC')
    stats = cursor.fetchall()
    conn.close()
    return stats

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def sanitize_filename(name: str) -> str:
    invalid = r'\/:*?"<>|'
    return ''.join(c for c in name if c not in invalid).strip() or "file"

def unique_path(dirpath: str, filename: str) -> str:
    base, ext = os.path.splitext(filename)
    candidate = os.path.join(dirpath, filename)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(dirpath, f"{base} ({counter}){ext}")
        counter += 1
    return candidate

async def get_chat_info(entity):
    try:
        if hasattr(entity, 'title'):
            return entity.id, entity.title
        elif hasattr(entity, 'first_name'):
            name = entity.first_name
            if entity.last_name:
                name += f" {entity.last_name}"
            return entity.id, name
        elif hasattr(entity, 'username'):
            return entity.id, f"@{entity.username}"
        else:
            return entity.id, "Unknown"
    except:
        return "Unknown", "Unknown"

async def fetch_message_from_link(link: str):

    m_c = re.match(
        r'https?://t\.me/c/(\d+)/(\d+)',
        link,
        flags=re.IGNORECASE
    )

    if m_c:
        chat_num = int(m_c.group(1))
        msg_id = int(m_c.group(2))

        full_chat_id = int(f"-100{chat_num}")

        try:
            entity = await client.get_entity(full_chat_id)
        except Exception as e:
            raise Exception(
                f"Failed to access the private/internal chat "
                f"(chat_num={chat_num}). "
                f"Make sure your session is a member of the chat and that the chat exists: {e}"
            )

        try:
            fetched = await client.get_messages(entity, ids=msg_id)
            return fetched, entity
        except Exception as e:
            raise Exception(
                f"Failed to retrieve the message."
                f"(chat_num={chat_num}, id={msg_id}): {e}"
            )

    m_user_msg = re.match(
        r'https?://t\.me/([^/\s]+)/(\d+)',
        link,
        flags=re.IGNORECASE
    )

    if m_user_msg:
        username = m_user_msg.group(1)
        msg_id = int(m_user_msg.group(2))

        try:
            entity = await client.get_entity(username)
        except Exception as e:
            raise Exception(
                f"Entity not found (username='{username}'): {e}"
            )

        try:
            fetched = await client.get_messages(entity, ids=msg_id)
            return fetched, entity
        except Exception as e:
            raise Exception(
                f"Failed to retrieve the message."
                f"(username='{username}', id={msg_id}): {e}"
            )

    try:
        fetched = await client.get_messages(link)

        if fetched:
            if isinstance(fetched, (list, tuple)):
                fetched = fetched[0] if fetched else None

            entity = await client.get_entity(fetched.peer_id)
            return fetched, entity

    except Exception as e:
        raise Exception(
            f"Failed to determine the link format "
            f"and direct retrieval also failed: {e}"
        )

    raise Exception(
        "None of the link processing methods worked."
    )
@client.on(events.NewMessage(outgoing=True, pattern=r'\.rsave(?:\s+(.+))?'))
async def handler_rsave(event):
    try:
        await event.delete()
    except Exception:
        pass

    try:
        reply = await event.get_reply_message()
        target_msg = None
        source_entity = None

        if reply and getattr(reply, 'media', None) is not None:
            target_msg = reply
            source_entity = await client.get_entity(reply.peer_id)
            print(f"Media found via reply: msg_id={getattr(reply, 'id', None)}")
        else:
            arg = event.pattern_match.group(1)

            if arg and re.fullmatch(r'-100\d+', arg.strip()):

                chat_id = int(arg.strip())

                try:
                    files, source_entity = await download_chat_profile_media(chat_id)

                    if not files:
                        await client.send_message(
                            event.chat_id,
                            "Profile media not found."
                        )
                        return

                    chat_info_id, chat_title = await get_chat_info(source_entity)

                    update_download_stats(chat_info_id, chat_title)

                    saved_messages = await client.get_entity('me')

                    for file_path in files:
                        await client.send_file(
                            saved_messages,
                            file_path,
                            caption=f"Profile media: {chat_title}"
                        )

                    await client.send_message(
                        event.chat_id,
                        f"Downloaded {len(files)} profile media file(s)."
                    )

                    return

                except Exception as e:
                    await client.send_message(
                        event.chat_id,
                        f"Error downloading profile media: {e}"
                    )
                    return
            if not arg:
                await client.send_message(event.chat_id, "Please reply to a media file or provide a URL in the format: .rsave <t.me link>")
                return

            link = arg.strip()
            found = re.search(r'https?://t\.me/\S+', link)
            if not found:
                await client.send_message(event.chat_id, "No t.me link found in the provided argument.")
                return
            link = found.group(0)
            print(f"Link found: {link}")

            try:
                fetched, source_entity = await fetch_message_from_link(link)
            except Exception as e:
                error_msg = f"An error occurred: {e}"
                print(error_msg)
                await client.send_message(event.chat_id, error_msg)
                return

            if not fetched:
                await client.send_message(event.chat_id, "Message not found for the provided link.")
                return

            if isinstance(fetched, (list, tuple)):
                fetched = fetched[0] if fetched else None

            if fetched and getattr(fetched, 'media', None) is not None:
                target_msg = fetched
                print(f"Media found from the link: msg_id={getattr(fetched, 'id', None)}")
            else:
                await client.send_message(event.chat_id, "No media found in the linked message.")
                return

        ensure_dir(DEST_DIR)

        filename = None
        try:
            if getattr(target_msg, 'file', None) and getattr(target_msg.file, 'name', None):
                filename = sanitize_filename(target_msg.file.name)
        except Exception:
            filename = None

        if not filename:
            ext = ""
            if isinstance(target_msg.media, MessageMediaPhoto):
                ext = ".jpg"
            elif isinstance(target_msg.media, MessageMediaDocument):
                mtype = getattr(target_msg.file, 'mime_type', '') if getattr(target_msg, 'file', None) else ''
                if "mp4" in mtype:
                    ext = ".mp4"
                elif "gif" in mtype:
                    ext = ".gif"
                elif "webp" in mtype:
                    ext = ".webp"
                elif "mpeg" in mtype or "mp3" in mtype:
                    ext = ".mp3"
                else:
                    ext = ".bin"
            else:
                ext = ".bin"
            filename = f"msg_{getattr(target_msg,'id','unknown')}{ext}"

        dest_path = unique_path(DEST_DIR, filename)
        print(f"Downloading -> {dest_path} ...")
        
        async def progress_callback(current, total):
            percent = (current / total) * 100
            print(f"Downloading: {percent:.1f}% ({current}/{total} bytes)")

        downloaded = await target_msg.download_media(file=dest_path, progress_callback=progress_callback)

        final_path = downloaded if (downloaded and os.path.exists(downloaded)) else dest_path
        if os.path.exists(final_path):
            success_msg = f"File saved successfully: {os.path.basename(final_path)}"
            print(success_msg)
            
            chat_id, chat_title = await get_chat_info(source_entity)
            update_download_stats(chat_id, chat_title)
            
            try:
                saved_messages = await client.get_entity('me')
                await client.send_file(saved_messages, final_path, caption=f"Downloaded: {chat_title}")
                print("File successfully sent to Saved Messages.")
            except Exception as e:
                print(f"Error sending to Saved Messages: {e}")
        else:
            error_msg = f"Failed to save the file: {final_path}"
            print(error_msg)
            await client.send_message(event.chat_id, error_msg)

    except Exception as e:
        error_msg = f"An unexpected error occurred: {e}"
        print(error_msg)
        await client.send_message(event.chat_id, error_msg)

@client.on(events.NewMessage(outgoing=True, pattern=r'\.com$'))
async def handler_com(event):
    try:
        await event.delete()
    except Exception:
        pass

    message = (
        "**Available Commands**\n\n"
        "`.rsave`\n"
        "• Reply to a media message to save it.\n"
        "• Or use: `.rsave <t.me link>`\n"
        "• Or use: `.rsave -100xxxxxxxxxx` to download a chat's profile media.\n\n"
        "`.info`\n"
        "• Show download statistics.\n\n"
        "`.help`\n"
        "• Show this command list.\n\n"
        "• Coder: @AliyHacker"
    )

    await client.send_message(event.chat_id, message, parse_mode="md")
    
@client.on(events.NewMessage(outgoing=True, pattern=r'\.info'))
async def handler_info(event):
    try:
        await event.delete()
    except Exception:
        pass

    stats = get_download_stats()
    if not stats:
        message = "No files have been downloaded yet."
    else:
        message = "Download Statistics:\n\n"
        total_downloads = 0
        
        for i, (chat_title, count, last_download) in enumerate(stats, 1):
            total_downloads += count
            last_dl = datetime.strptime(last_download, '%Y-%m-%d %H:%M:%S').strftime('%d.%m.%Y %H:%M')
            message += f"{i}. {chat_title}: {count} times (last: {last_dl})\n"
        
        message += f"\nTotal: {total_downloads} {'file' if total_downloads == 1 else 'files'} downloaded."
    
    await client.send_message(event.chat_id, message)

async def download_chat_profile_media(chat_id: int):
    try:
        entity = await client.get_entity(chat_id)
    except Exception as e:
        raise Exception(f"Chat not found: {e}")

    chat_title = getattr(entity, 'title', str(chat_id))

    ensure_dir(DEST_DIR)

    profile_dir = os.path.join(
        DEST_DIR,
        sanitize_filename(chat_title)
    )

    ensure_dir(profile_dir)

    downloaded_files = []

    async for photo in client.iter_profile_photos(entity):
        try:
            photo_path = await client.download_media(
                photo,
                file=profile_dir
            )

            if photo_path:
                downloaded_files.append(photo_path)

        except Exception as e:
            print(f"Error uploading avatar: {e}")

    return downloaded_files, entity
    
if __name__ == "__main__":
    init_database()
    
    print("Userbot started. .com and .rsave commands are ready.")
    client.start()
    client.run_until_disconnected()
    # by @AliyHacker
