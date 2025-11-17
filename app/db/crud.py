import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, update, delete
from sqlalchemy.orm import joinedload, selectinload
from typing import List, Optional, Tuple

from app.db.models import User, Group, GroupMember, LatestNews, MemberStatus, PhotoLog
from app.utils.group_code_gen import generate_group_code


async def get_or_create_user(session: AsyncSession, telegram_id: int) -> User:
    """
    Gets a user by their Telegram ID. If they don't exist,
    creates a new user entry with just the ID.
    """
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(telegram_id=telegram_id)
        session.add(user)
        await session.commit()
        await session.refresh(user)

    return user


async def get_all_users(session: AsyncSession) -> List[User]:
    """
    Fetches all users from the database for broadcasting.
    """
    result = await session.execute(select(User))
    return result.scalars().all()


async def update_user_details(session: AsyncSession, telegram_id: int, student_id: str, name: str,
                              family_name: str) -> User:
    """
    Updates the details of an existing user.
    """
    user = await get_or_create_user(session, telegram_id)
    user.student_id = student_id
    user.name = name
    user.family_name = family_name

    await session.commit()
    await session.refresh(user)
    return user


async def get_user_by_tg_id(session: AsyncSession, telegram_id: int) -> Optional[User]:
    """
    Fetches a single user by their Telegram ID.
    """
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    return result.scalar_one_or_none()


async def get_active_group_for_user(session: AsyncSession, user_id: int) -> Optional[Group]:
    """
    Finds the *active* group a user is in. Returns the Group object or None.
    """
    result = await session.execute(
        select(Group)
        .join(GroupMember)
        .where(
            (GroupMember.user_id == user_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )
    return result.scalar_one_or_none()


async def create_new_group(session: AsyncSession, creator_id: int, student_id: str, name: str,
                           family_name: str) -> Group:
    """
    Creates a new group, adds the creator as the first active member.
    """
    creator = await update_user_details(session, creator_id, student_id, name, family_name)

    group_code = await generate_group_code(session)

    new_group = Group(group_code=group_code, score=0)
    session.add(new_group)
    await session.flush()

    member_link = GroupMember(
        user_id=creator.telegram_id,
        group_id=new_group.id,
        status=MemberStatus.ACTIVE
    )
    session.add(member_link)

    await session.commit()
    await session.refresh(new_group)
    return new_group


async def add_pending_member_to_group(session: AsyncSession, group_id: int, tg_id: int, student_id: str, name: str,
                                      family_name: str) -> User:
    """
    Adds a new user to the system (with details) and links them
    to a group with 'pending' status.
    """
    new_member = await update_user_details(session, tg_id, student_id, name, family_name)

    member_link = GroupMember(
        user_id=new_member.telegram_id,
        group_id=group_id,
        status=MemberStatus.PENDING
    )
    session.add(member_link)
    await session.commit()
    return new_member


async def activate_pending_member(session: AsyncSession, user_id: int, group_id: int) -> bool:
    """
    Activates a user's membership in a group (e.g., they accepted an invite).
    Returns True on success, False if group is full.
    """
    active_members_count = await session.scalar(
        select(func.count(GroupMember.id))
        .where(
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )

    if active_members_count >= 5:
        return False

    stmt = (
        update(GroupMember)
        .where(
            (GroupMember.user_id == user_id) &
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.PENDING)
        )
        .values(status=MemberStatus.ACTIVE)
    )
    result = await session.execute(stmt)
    await session.commit()

    return result.rowcount > 0


async def decline_pending_member(session: AsyncSession, user_id: int, group_id: int):
    """
    Removes a pending member link (e.g., they declined an invite).
    """
    stmt = (
        delete(GroupMember)
        .where(
            (GroupMember.user_id == user_id) &
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.PENDING)
        )
    )
    await session.execute(stmt)
    await session.commit()


async def leave_group_and_cleanup(session: AsyncSession, user_id: int, group_id: int) -> bool:
    """
    Removes an active member from a group.
    If they are the last active member, deletes all pending members
    and the group itself.
    """
    stmt = (
        delete(GroupMember)
        .where(
            (GroupMember.user_id == user_id) &
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )
    result = await session.execute(stmt)

    if result.rowcount == 0:
        return False

    active_count = await session.scalar(
        select(func.count(GroupMember.id))
        .where(
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )

    if active_count == 0:
        await session.execute(
            delete(GroupMember)
            .where(
                (GroupMember.group_id == group_id) &
                (GroupMember.status == MemberStatus.PENDING)
            )
        )

        await session.execute(
            delete(Group).where(Group.id == group_id)
        )

    await session.commit()
    return True


async def get_group_by_code(session: AsyncSession, code: str) -> Optional[Group]:
    """
    Finds a group by its unique 5-digit code.
    """
    result = await session.execute(
        select(Group).where(Group.group_code == code)
    )
    return result.scalar_one_or_none()


async def get_group_active_members(session: AsyncSession, group_id: int) -> List[User]:
    """
    Gets a list of all *active* User objects for a given group.
    """
    result = await session.execute(
        select(User)
        .join(GroupMember)
        .where(
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )
    return result.scalars().all()


async def modify_group_score(session: AsyncSession, group_code: str, score_change: int) -> Optional[Group]:
    """
    Adds or subtracts from a group's score.
    Returns the updated Group object.
    """
    group = await get_group_by_code(session, group_code)
    if group:
        group.score += score_change
        await session.commit()
        await session.refresh(group)
    return group


async def get_all_groups_info(session: AsyncSession) -> List[Group]:
    """
    Fetches all groups with their members' details preloaded.
    """
    result = await session.execute(
        select(Group)
        .options(
            selectinload(Group.members)
            .selectinload(GroupMember.user)
        )
        .order_by(Group.score.desc())
    )
    return result.scalars().unique().all()


async def get_group_and_members(session: AsyncSession, user_id: int) -> Optional[Tuple[Group, List[User]]]:
    """
    Gets the user's active group and all its active members.
    """
    group = await get_active_group_for_user(session, user_id)
    if not group:
        return None

    members = await get_group_active_members(session, group.id)
    return group, members


async def set_latest_news(session: AsyncSession, file_id: Optional[str], caption: Optional[str]):
    """
    Updates or inserts the 'latest_news' row.
    """
    existing_news = await session.get(LatestNews, 1)

    if existing_news:
        existing_news.file_id = file_id
        existing_news.caption = caption
        existing_news.updated_at = func.now()
    else:
        new_news = LatestNews(
            id=1,
            file_id=file_id,
            caption=caption
        )
        session.add(new_news)

    await session.commit()


async def get_latest_news(session: AsyncSession) -> Optional[LatestNews]:
    """
    Fetches the one and only 'latest_news' row.
    """
    return await session.get(LatestNews, 1)


async def get_leaderboard_and_user_rank(session: AsyncSession, user_id: int) -> dict:
    """
    A comprehensive function to get all leaderboard data.
    """
    data = {
        "top_5": [],
        "user_group_rank": None,
        "user_group_score": None,
        "gap_to_first": None,
        "all_scores_zero": True,
        "total_groups": 0
    }

    user_group = await get_active_group_for_user(session, user_id)

    ranked_groups_cte = (
        select(
            Group.id,
            Group.group_code,
            Group.score,
            func.rank().over(order_by=Group.score.desc()).label('rank')
        )
        .select_from(Group)
        .cte('ranked_groups')
    )

    result = await session.execute(
        select(
            ranked_groups_cte.c.id,
            ranked_groups_cte.c.group_code,
            ranked_groups_cte.c.score,
            ranked_groups_cte.c.rank
        )
        .order_by(ranked_groups_cte.c.rank)
    )

    all_groups_ranked = result.all()

    if not all_groups_ranked:
        return data

    data["total_groups"] = len(all_groups_ranked)
    data["top_5"] = all_groups_ranked[:5]

    first_place_score = all_groups_ranked[0].score
    if first_place_score > 0:
        data["all_scores_zero"] = False

    if user_group:
        for group in all_groups_ranked:
            if group.id == user_group.id:
                data["user_group_rank"] = group.rank
                data["user_group_score"] = group.score

                if group.rank == 1:
                    data["gap_to_first"] = 0
                elif not data["all_scores_zero"]:
                    data["gap_to_first"] = first_place_score - group.score
                break

    return data


async def log_user_photo(session: AsyncSession, user_id: int):
    """
    Adds an entry to the photo log for a user.
    """
    new_log = PhotoLog(user_id=user_id)
    session.add(new_log)
    await session.commit()


async def get_user_photo_count_24h(session: AsyncSession, user_id: int) -> int:
    """
    Counts how many photos a user has sent in the last 24 hours.
    """
    twenty_four_hours_ago = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=24)

    result = await session.execute(
        select(func.count(PhotoLog.id))
        .where(
            (PhotoLog.user_id == user_id) &
            (PhotoLog.timestamp > twenty_four_hours_ago)
        )
    )
    return result.scalar_one()


# --- NEW FUNCTION FOR API ---

async def get_all_data_for_api(session: AsyncSession) -> List[dict]:
    """
    Fetches all groups and their members/details in a JSON-serializable format.
    """
    # Use the existing get_all_groups_info which is already optimized
    all_groups = await get_all_groups_info(session)

    api_data = []

    for group in all_groups:
        members_data = []
        for member_link in group.members:
            user = member_link.user
            members_data.append({
                "telegram_id": user.telegram_id,
                "student_id": user.student_id,
                "name": user.name,
                "family_name": user.family_name,
                "status": member_link.status.value if member_link.status else 'N/A'
            })

        api_data.append({
            "group_code": group.group_code,
            "score": group.score,
            "members": members_data
        })

    return api_data