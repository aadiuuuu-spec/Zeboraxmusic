# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

from pyrogram import errors, filters, types

from anony import anon, app, db, lang, queue, tg, yt
from anony.helpers import admin_check, buttons, can_manage_vc


@app.on_callback_query(filters.regex("cancel_dl") & ~app.bl_users)
@lang.language()
async def cancel_dl(_, query: types.CallbackQuery):
    await query.answer()
    await tg.cancel(query)


@app.on_callback_query(filters.regex("controls") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _controls(_, query: types.CallbackQuery):
    args = query.data.split()
    action, chat_id = args[1], int(args[2])
    qaction = len(args) == 4
    user = query.from_user.mention

    if not await db.get_call(chat_id):
        try:
            return await query.answer(query.lang["not_playing"], show_alert=True)
        except errors.QueryIdInvalid:
            try:
                await query.message.delete()
            except Exception:
                pass
            return

    if action == "status":
        return await query.answer()

    try:
        await query.answer(query.lang["processing"], show_alert=True)
    except errors.QueryIdInvalid:
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if action == "pause":
        if not await db.playing(chat_id):
            return await query.answer(query.lang["play_already_paused"], show_alert=True)
        await anon.pause(chat_id)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(chat_id, query.lang["paused"], False)
            )
        return await query.edit_message_reply_markup(
            reply_markup=buttons.controls(chat_id, playing=False)
        )

    elif action == "resume":
        if await db.playing(chat_id):
            return await query.answer(query.lang["play_not_paused"], show_alert=True)
        await anon.resume(chat_id)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(chat_id, query.lang["playing"], True)
            )
        return await query.edit_message_reply_markup(
            reply_markup=buttons.controls(chat_id, playing=True)
        )

    elif action == "skip":
        await anon.play_next(chat_id)
        reply = query.lang["play_skipped"].format(user)

    elif action == "force":
        pos, media = queue.check_item(chat_id, args[3])
        if not media or pos == -1:
            return await query.edit_message_text(query.lang["play_expired"])
        m_id = queue.get_current(chat_id).message_id
        queue.force_add(chat_id, media, remove=pos)
        try:
            await app.delete_messages(chat_id=chat_id, message_ids=[m_id, media.message_id], revoke=True)
            media.message_id = None
        except Exception:
            pass
        msg = await app.send_message(chat_id=chat_id, text=query.lang["play_next"])
        if not media.file_path:
            media.file_path = await yt.download(media.id, video=media.video)
        media.message_id = msg.id
        return await anon.play_media(chat_id, msg, media)

    elif action == "replay":
        media = queue.get_current(chat_id)
        media.user = user
        await anon.replay(chat_id)
        reply = query.lang["play_replayed"].format(user)

    elif action == "stop":
        await anon.stop(chat_id)
        reply = query.lang["play_stopped"].format(user)

    if action in ["skip", "replay", "stop"]:
        try:
            await query.message.reply_text(reply, quote=False)
            await query.message.delete()
        except Exception:
            pass


@app.on_callback_query(filters.regex(r"^autoplay (enable|disable|toggle) ") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _autoplay_toggle(_, query: types.CallbackQuery):
    action, chat_id = query.data.split()[1:]
    chat_id = int(chat_id)
    enabled = not await db.get_autoplay(chat_id) if action == "toggle" else action == "enable"
    await db.set_autoplay(chat_id, enabled)
    status = "ᴇɴᴀʙʟᴇᴅ" if enabled else "ᴅɪsᴀʙʟᴇᴅ"
    if action == "toggle":
        await query.answer("Autoplay enabled" if enabled else "Autoplay disabled", show_alert=True)
        try:
            await query.edit_message_reply_markup(
                reply_markup=buttons.controls(chat_id, playing=await db.playing(chat_id))
            )
        except Exception:
            pass
        return
    text = (
        "<blockquote>⚡ <b>ᴀᴜᴛᴏᴘʟᴀʏ sᴇᴛᴛɪɴɢs</b>\n\n"
        f"ᴀᴜᴛᴏᴘʟᴀʏ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <b>{status}</b>."
        "</blockquote>"
    )
    await query.answer("Autoplay enabled" if enabled else "Autoplay disabled")
    await query.edit_message_text(
        text, reply_markup=buttons.autoplay_markup(chat_id)
    )


_HELP_PAGE_FALLBACKS = [
    "<u><b>PLAYBACK</b></u>\n\n<blockquote>/play [song, URL or reply to audio] — Play audio.\n/playforce — Force playback.\n/vplay [query or URL] — Play video.\n/vplayforce — Force video playback.\n/pause — Pause playback.\n/resume — Resume playback.\n/skip or /next — Skip the current track.\n/stop or /end — Stop playback.\n/seek [seconds] — Seek forward.\n/seekback [seconds] — Seek backward.\n/loop [count|off] — Repeat the current track.\n/autoplay [on|off] — Toggle related-track autoplay.\n-f — Force playback; use as the first argument.\nExample: /play -f song name</blockquote>",
    "<u><b>GROUP SETTINGS</b></u>\n\n<blockquote>/auth — Authorize a user.\n/unauth — Remove authorization.\n/authlist — List authorized users.\n/playmode — Change playback mode.\n/settings — Open group settings.\n/lang — Change chat language.\n/language — Change chat language.\n/admincache — Refresh admin cache.\n/reload — Refresh admin cache.</blockquote>",
    "<u><b>TOOLS</b></u>\n\n<blockquote>/ping — Check bot response.\n/alive — Check bot status.\n/stats — Show bot statistics.\n/queue — Show the current queue.\n/playing — Show the current track.\n/shuffle — Shuffle upcoming tracks.\n/clearqueue — Clear upcoming tracks.\n/clearq — Clear upcoming tracks.</blockquote>",
    "<u><b>OWNER / SUDO</b></u>\n\n<blockquote>/blacklist — Blacklist a chat or user.\n/unblacklist — Remove a chat or user from blacklist.\n/whitelist — Remove a chat or user from blacklist.\n/broadcast — Broadcast a replied-to message.\n-nochat — Exclude groups from broadcast.\n-user — Include users in broadcast.\n-copy — Copy instead of forwarding.\n/ac — Count active voice chats.\n/activevc — List active voice chats.\n/eval — Run code.\n/exec — Run code.\n/logs — Send logs.\n/logger — Toggle logging.\n/restart — Restart the bot.\n/addsudo — Add a sudo user.\n/delsudo — Remove a sudo user.\n/rmsudo — Remove a sudo user.\n/listsudo — List sudo users.\n/sudolist — List sudo users.\n/banall — Owner-only group cleanup.\n/sbanall — Stop group cleanup.\n/t — Add a message-deletion target.\n/r — Release a target.\n/targets — List targets.</blockquote>"
]

@app.on_callback_query(filters.regex("help") & ~app.bl_users)
@lang.language()
async def _help(_, query: types.CallbackQuery):
    data = query.data.split()
    if len(data) == 1:
        return await query.answer(url=f"https://t.me/{app.username}?start=help")
    if data[1] == "back":
        return await query.edit_message_text(
            text=query.lang.get("help_intro", "Choose a section below to see available commands."),
            reply_markup=buttons.help_markup(query.lang),
        )
    if data[1] == "close":
        try:
            await query.message.delete()
            return await query.message.reply_to_message.delete()
        except Exception:
            return
    if len(data) != 2 or not data[1].startswith("page"):
        return await query.answer()
    try:
        page = int(data[1][4:])
    except ValueError:
        return await query.answer()
    if page < 0 or page >= len(_HELP_PAGE_FALLBACKS):
        return await query.answer()
    await query.edit_message_text(
        text=query.lang.get(f"help_page_{page}", _HELP_PAGE_FALLBACKS[page]),
        reply_markup=buttons.help_markup(query.lang, True),
    )


@app.on_callback_query(filters.regex("settings") & ~app.bl_users)
@lang.language()
@admin_check
async def _settings_cb(_, query: types.CallbackQuery):
    cmd = query.data.split()
    if len(cmd) == 1:
        return await query.answer()
    await query.answer(query.lang["processing"], show_alert=True)

    chat_id = query.message.chat.id
    _admin = await db.get_play_mode(chat_id)
    _delete = await db.get_cmd_delete(chat_id)
    _language = await db.get_lang(chat_id)

    if cmd[1] == "delete":
        _delete = not _delete
        await db.set_cmd_delete(chat_id, _delete)
    elif cmd[1] == "play":
        await db.set_play_mode(chat_id, _admin)
        _admin = not _admin
    await query.edit_message_reply_markup(
        reply_markup=buttons.settings_markup(
            query.lang,
            _admin,
            _delete,
            _language,
            chat_id,
        )
    )
