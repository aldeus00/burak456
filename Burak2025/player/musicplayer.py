import asyncio
import os
from pyrogram import Client
from pytgcalls import PyTgCalls
from pytgcalls.types.input_stream import AudioPiped
from pytgcalls.types.stream import StreamAudioEnded
from yt_dlp import YoutubeDL
import config
from core import mongo

YDL_OPTS = {
    "format": "bestaudio/best",
    "outtmpl": f"{config.DOWNLOADS_DIR}/%(title)s.%(ext)s",
    "quiet": True,
    "noplaylist": True,
}

class MusicPlayer:
    def __init__(self, assistant: Client):
        self.assistant = assistant
        self.call = PyTgCalls(self.assistant)
        self.call.on_stream_end()(self._on_stream_end)
        os.makedirs(config.DOWNLOADS_DIR, exist_ok=True)
        self._playing = {}
        self._paused = set()

    async def start(self):
        await self.call.start()
        mongo.init()

    async def download_song(self, query: str):
        loop = asyncio.get_event_loop()
        try:
            info = await loop.run_in_executor(None, lambda: YoutubeDL(YDL_OPTS).extract_info(query, download=True))
            filename = YoutubeDL(YDL_OPTS).prepare_filename(info)
            return filename
        except:
            return None

    async def play_song(self, chat_id: int, query: str):
        # Eğer zaten çalıyorsa playlist’e ekle
        if chat_id in self._playing:
            await mongo.add_song_to_playlist(chat_id, query)
            return None

        # Şarkıyı indirip çal
        song_file = await self.download_song(query)
        if not song_file or not os.path.exists(song_file):
            return None
        self._playing[chat_id] = song_file
        await self.call.join_group_call(chat_id, AudioPiped(song_file))
        return song_file

    async def pause(self, chat_id: int):
        if chat_id in self._playing:
            await self.call.pause_stream(chat_id)
            self._paused.add(chat_id)

    async def resume(self, chat_id: int):
        if chat_id in self._paused:
            await self.call.resume_stream(chat_id)
            self._paused.remove(chat_id)

    async def skip(self, chat_id: int):
        next_song = await mongo.pop_next_song(chat_id)
        if next_song:
            await self.play_song(chat_id, next_song)
            return next_song
        return None

    async def leave(self, chat_id: int):
        await self.call.leave_group_call(chat_id)
        self._playing.pop(chat_id, None)
        self._paused.discard(chat_id)

    async def _on_stream_end(self, _, update: StreamAudioEnded):
        chat_id = update.chat_id
        next_song = await mongo.pop_next_song(chat_id)
        if next_song:
            await self.play_song(chat_id, next_song)
