from motor.motor_asyncio import AsyncIOMotorClient
import config

_client = None
db = None

def init():
    global _client, db
    if not config.MONGO_DB_URI:
        return
    _client = AsyncIOMotorClient(config.MONGO_DB_URI)
    db = _client.get_default_database()

async def add_song_to_playlist(chat_id: int, song: str):
    await db.playlists.update_one({"chat_id": chat_id}, {"$push": {"songs": song}}, upsert=True)

async def get_playlist(chat_id: int):
    doc = await db.playlists.find_one({"chat_id": chat_id})
    return doc or {"chat_id": chat_id, "songs": []}

async def pop_next_song(chat_id: int):
    doc = await get_playlist(chat_id)
    songs = doc.get("songs", [])
    if not songs:
        return None
    next_song = songs.pop(0)
    await db.playlists.update_one({"chat_id": chat_id}, {"$set": {"songs": songs}})
    return next_song

async def get_all_chats():
    return await db.playlists.distinct("chat_id")
