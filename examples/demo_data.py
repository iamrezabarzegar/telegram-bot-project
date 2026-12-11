"""Fill a local SQLite database with fictional teams so the export API can be tried without Telegram.

Every student ID and Telegram ID here is made up. The script always writes to demo.db
in the current folder, whatever DATABASE_URL says, so it can never touch a real
database. It uses the project's own models and database functions.

Usage, from the repository root:
    python examples/demo_data.py
    DATABASE_URL=sqlite+aiosqlite:///demo.db API_SECRET_KEY=demo-key python api.py
"""
import asyncio
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///demo.db"
os.environ.setdefault("BOT_TOKEN", "000000:demo-token-not-used")
os.environ.setdefault("ADMIN_IDS", "9000001")
os.environ.setdefault("API_SECRET_KEY", "demo-key")

from app.db import crud  # noqa: E402
from app.db.engine import async_session_factory, init_db  # noqa: E402

ADMIN = 9000001
# (telegram_id, student_id) of fictional students; the first of each team creates it.
TEAMS = {
    "Team A": [(1001, "S-1001"), (1002, "S-1002"), (1003, "S-1003")],
    "Team B": [(2001, "S-2001"), (2002, "S-2002")],
    "Team C": [(3001, "S-3001"), (3002, "S-3002"), (3003, "S-3003"), (3004, "S-3004")],
}
SCORES = {1001: [12, -3], 1002: [4], 1003: [6], 2001: [15], 2002: [5], 3001: [7], 3002: [2], 3003: [3], 3004: [1]}


async def main():
    if os.path.exists("demo.db"):
        os.remove("demo.db")
    await init_db()
    async with async_session_factory() as session:
        for team, members in TEAMS.items():
            creator_id, creator_sid = members[0]
            await crud.get_or_create_user(session, creator_id)
            await crud.update_user_details(session, creator_id, creator_sid)
            group = await crud.create_new_group(session, creator_id, creator_sid)
            for tg_id, sid in members[1:]:
                await crud.get_or_create_user(session, tg_id)
                await crud.update_user_details(session, tg_id, sid)
                await crud.add_pending_member_to_group(session, group.id, tg_id, sid)
                await crud.activate_pending_member(session, tg_id, group.id)
            print(f"{team}: code {group.group_code}, {len(members)} active members")
        for tg_id, changes in SCORES.items():
            for change in changes:
                await crud.modify_user_score(session, tg_id, ADMIN, change)
        for _ in range(2):
            await crud.log_user_photo(session, 1001)
        await session.commit()
        print("Photos logged for S-1001 in the last 24 h:", await crud.get_user_photo_count_24h(session, 1001))
        for item in await crud.get_all_groups_info(session):
            print(f"group {item['group'].group_code}: total score {item['score']}")
    print("Wrote demo.db")


if __name__ == "__main__":
    asyncio.run(main())
