import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, update, delete
from sqlalchemy.orm import joinedload, selectinload
from typing import List, Optional, Tuple

from app.db.models import User, Group, GroupMember, LatestNews, MemberStatus, PhotoLog, ScoreLog
from app.utils.group_code_gen import generate_group_code


# --- User Functions ---

async def get_or_create_user(session: AsyncSession, telegram_id: int) -> User:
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
    result = await session.execute(select(User))
    return result.scalars().all()


async def update_user_details(session: AsyncSession, telegram_id: int, student_id: str) -> User:
    """
    Updates user details. Removed Name and Family Name.
    """
    user = await get_or_create_user(session, telegram_id)
    user.student_id = student_id

    await session.commit()
    await session.refresh(user)
    return user


async def get_user_by_tg_id(session: AsyncSession, telegram_id: int) -> Optional[User]:
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    return result.scalar_one_or_none()


async def get_user_by_student_id(session: AsyncSession, student_id: str) -> Optional[User]:
    """
    Finds a user by their Student ID (for Admin lookup).
    """
    result = await session.execute(
        select(User).where(User.student_id == student_id)
    )
    return result.scalar_one_or_none()


# --- Group & GroupMember Functions ---

async def get_active_group_for_user(session: AsyncSession, user_id: int) -> Optional[Group]:
    result = await session.execute(
        select(Group)
        .join(GroupMember)
        .where(
            (GroupMember.user_id == user_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )
    return result.scalar_one_or_none()


async def create_new_group(session: AsyncSession, creator_id: int, student_id: str) -> Group:
    # Update creator details (without names)
    creator = await update_user_details(session, creator_id, student_id)

    group_code = await generate_group_code(session)

    # Group no longer has a direct score column
    new_group = Group(group_code=group_code)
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


async def add_pending_member_to_group(session: AsyncSession, group_id: int, tg_id: int, student_id: str) -> User:
    new_member = await update_user_details(session, tg_id, student_id)

    member_link = GroupMember(
        user_id=new_member.telegram_id,
        group_id=group_id,
        status=MemberStatus.PENDING
    )
    session.add(member_link)
    await session.commit()
    return new_member


async def activate_pending_member(session: AsyncSession, user_id: int, group_id: int) -> bool:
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
        # Delete pending members first
        await session.execute(
            delete(GroupMember)
            .where(
                (GroupMember.group_id == group_id) &
                (GroupMember.status == MemberStatus.PENDING)
            )
        )
        # Delete group
        await session.execute(
            delete(Group).where(Group.id == group_id)
        )

    await session.commit()
    return True


async def get_group_by_code(session: AsyncSession, code: str) -> Optional[Group]:
    result = await session.execute(
        select(Group).where(Group.group_code == code)
    )
    return result.scalar_one_or_none()


async def get_group_active_members(session: AsyncSession, group_id: int) -> List[User]:
    result = await session.execute(
        select(User)
        .join(GroupMember)
        .where(
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )
    return result.scalars().all()


# --- Score Logic ---

async def modify_user_score(session: AsyncSession, user_id: int, admin_id: int, score_change: int):
    """
    Adds a new entry to ScoreLog.
    """
    new_log = ScoreLog(
        user_id=user_id,
        admin_id=admin_id,
        score_change=score_change
    )
    session.add(new_log)
    await session.commit()


async def get_user_total_score(session: AsyncSession, user_id: int) -> int:
    """
    Calculates user score by summing all logs.
    """
    result = await session.execute(
        select(func.sum(ScoreLog.score_change))
        .where(ScoreLog.user_id == user_id)
    )
    total = result.scalar()
    return total if total is not None else 0


async def get_group_total_score(session: AsyncSession, group_id: int) -> int:
    """
    Calculates group score by summing scores of all active members.
    """
    # 1. Get all active user IDs in the group
    result_users = await session.execute(
        select(GroupMember.user_id)
        .where(
            (GroupMember.group_id == group_id) &
            (GroupMember.status == MemberStatus.ACTIVE)
        )
    )
    user_ids = result_users.scalars().all()

    if not user_ids:
        return 0

    # 2. Sum score logs for those users
    result_score = await session.execute(
        select(func.sum(ScoreLog.score_change))
        .where(ScoreLog.user_id.in_(user_ids))
    )
    total = result_score.scalar()
    return total if total is not None else 0


# --- Display & Leaderboard ---

async def get_all_groups_info(session: AsyncSession) -> List[dict]:
    """
    Returns list of dicts with group info, members, and calculated scores.
    """
    # Fetch groups with members
    result = await session.execute(
        select(Group).options(selectinload(Group.members).selectinload(GroupMember.user))
    )
    groups = result.scalars().unique().all()

    output = []
    for group in groups:
        group_score = await get_group_total_score(session, group.id)
        output.append({
            "group": group,
            "score": group_score,
            "members": group.members
        })

    # Sort by score descending
    output.sort(key=lambda x: x['score'], reverse=True)
    return output


async def get_group_and_members(session: AsyncSession, user_id: int) -> Optional[Tuple[Group, List[User], int]]:
    group = await get_active_group_for_user(session, user_id)
    if not group:
        return None

    members = await get_group_active_members(session, group.id)
    score = await get_group_total_score(session, group.id)
    return group, members, score


# --- News Functions ---

async def set_latest_news(session: AsyncSession, file_id: Optional[str], caption: Optional[str]):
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
    return await session.get(LatestNews, 1)


# --- Leaderboard (Complex) ---

async def get_leaderboard_and_user_rank(session: AsyncSession, user_id: int) -> dict:
    """
    Calculates leaderboard dynamically.
    """
    # Get all groups info (already sorted by score)
    all_groups_data = await get_all_groups_info(session)

    data = {
        "top_5": [],
        "user_group_rank": None,
        "user_group_score": None,
        "gap_to_first": None,
        "all_scores_zero": True,
        "total_groups": len(all_groups_data)
    }

    if not all_groups_data:
        return data

    # Populate top 5
    # Structure of item in all_groups_data: {'group': GroupObj, 'score': int, ...}
    for i, item in enumerate(all_groups_data[:5]):
        data["top_5"].append({
            "rank": i + 1,
            "group_code": item['group'].group_code,
            "score": item['score']
        })

    first_place_score = all_groups_data[0]['score']
    if first_place_score > 0:
        data["all_scores_zero"] = False

    # Find user rank
    user_group = await get_active_group_for_user(session, user_id)
    if user_group:
        for i, item in enumerate(all_groups_data):
            if item['group'].id == user_group.id:
                data["user_group_rank"] = i + 1
                data["user_group_score"] = item['score']

                if i == 0:
                    data["gap_to_first"] = 0
                elif not data["all_scores_zero"]:
                    data["gap_to_first"] = first_place_score - item['score']
                break

    return data


# --- Photo Log ---

async def log_user_photo(session: AsyncSession, user_id: int):
    new_log = PhotoLog(user_id=user_id)
    session.add(new_log)
    await session.commit()


async def get_user_photo_count_24h(session: AsyncSession, user_id: int) -> int:
    twenty_four_hours_ago = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=24)
    result = await session.execute(
        select(func.count(PhotoLog.id))
        .where(
            (PhotoLog.user_id == user_id) &
            (PhotoLog.timestamp > twenty_four_hours_ago)
        )
    )
    return result.scalar_one()


# --- NEW FUNCTION FOR API (Updated) ---

async def get_all_data_for_api(session: AsyncSession) -> List[dict]:
    """
    Fetches all groups, members, and detailed score logs for the API.
    """
    all_groups = await get_all_groups_info(session)

    api_data = []

    for item in all_groups:
        group = item['group']
        members_data = []

        for member_link in group.members:
            user = member_link.user

            # Get User Total Score
            user_score = await get_user_total_score(session, user.telegram_id)

            # Get detailed score logs per admin
            # Query all logs for this user
            logs_result = await session.execute(
                select(ScoreLog)
                .where(ScoreLog.user_id == user.telegram_id)
            )
            logs = logs_result.scalars().all()

            # Aggregate by admin (summing multiple changes by same admin)
            admin_scores = {}
            for log in logs:
                admin_id_str = str(log.admin_id)
                if admin_id_str in admin_scores:
                    admin_scores[admin_id_str] += log.score_change
                else:
                    admin_scores[admin_id_str] = log.score_change

            # Convert integer values to string as requested in prompt (e.g. "-61")
            formatted_admin_scores = {k: str(v) for k, v in admin_scores.items()}

            members_data.append({
                "telegram_id": user.telegram_id,
                "student_id": user.student_id,
                # "name": user.name,  <-- Removed
                # "family_name": user.family_name, <-- Removed
                "status": member_link.status.value if member_link.status else 'N/A',
                "user_total_score": user_score,
                "score_details": formatted_admin_scores
            })

        api_data.append({
            "group_code": group.group_code,
            "group_total_score": item['score'],
            "members": members_data
        })

    return api_data