import aiosqlite

DB_PATH = "bot.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # Groups table
        await db.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            chat_id INTEGER PRIMARY KEY,
            limit_invites INTEGER NOT NULL DEFAULT 0,
            required_channel_id INTEGER,
            required_channel_link TEXT
        )
        """)

        # Users table (per group)
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            invites INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (chat_id, user_id)
        )
        """)

        await db.commit()


# -------------------------
# GROUPS
# -------------------------
async def ensure_group(chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO groups(chat_id) VALUES (?)",
            (chat_id,)
        )
        await db.commit()


async def get_all_groups() -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT chat_id FROM groups")
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def set_group_limit(chat_id: int, limit: int):
    await ensure_group(chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE groups SET limit_invites=? WHERE chat_id=?",
            (limit, chat_id)
        )
        await db.commit()


async def get_group_limit(chat_id: int) -> int:
    await ensure_group(chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT limit_invites FROM groups WHERE chat_id=?",
            (chat_id,)
        )
        row = await cur.fetchone()
        return int(row[0]) if row else 0


async def set_required_channel(chat_id: int, channel_id: int | None, channel_link: str | None):
    await ensure_group(chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE groups SET required_channel_id=?, required_channel_link=? WHERE chat_id=?",
            (channel_id, channel_link, chat_id)
        )
        await db.commit()


async def get_required_channel(chat_id: int) -> tuple[int | None, str | None]:
    await ensure_group(chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT required_channel_id, required_channel_link FROM groups WHERE chat_id=?",
            (chat_id,)
        )
        row = await cur.fetchone()
        if not row:
            return None, None
        return row[0], row[1]


async def count_groups() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM groups")
        row = await cur.fetchone()
        return int(row[0]) if row else 0


# -------------------------
# USERS / INVITES
# -------------------------
async def ensure_user(user_id: int, chat_id: int):
    await ensure_group(chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users(chat_id, user_id, invites) VALUES (?, ?, 0)",
            (chat_id, user_id)
        )
        await db.commit()


async def add_invites(user_id: int, chat_id: int, count: int):
    await ensure_user(user_id, chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET invites = invites + ? WHERE chat_id=? AND user_id=?",
            (count, chat_id, user_id)
        )
        await db.commit()


async def get_invited(user_id: int, chat_id: int) -> int:
    await ensure_user(user_id, chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT invites FROM users WHERE chat_id=? AND user_id=?",
            (chat_id, user_id)
        )
        row = await cur.fetchone()
        return int(row[0]) if row else 0


async def count_users() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        row = await cur.fetchone()
        return int(row[0]) if row else 0


async def top_inviters(chat_id: int, limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT user_id, invites FROM users WHERE chat_id=? ORDER BY invites DESC LIMIT ?",
            (chat_id, limit)
        )
        rows = await cur.fetchall()
        return [(r[0], r[1]) for r in rows]
