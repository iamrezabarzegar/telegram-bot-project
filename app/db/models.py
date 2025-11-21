import datetime
import enum
from sqlalchemy import (
    create_engine, Column, Integer, String, BigInteger,
    ForeignKey, DateTime, func, UniqueConstraint, Enum
)
from sqlalchemy.orm import declarative_base, relationship, backref
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# --- Base Model ---
Base = declarative_base()


# --- Enum for GroupMember Status ---
class MemberStatus(enum.Enum):
    PENDING = 'pending'
    ACTIVE = 'active'


class User(Base):
    """
    Model for a Telegram User.
    Name and Family Name removed as requested.
    """
    __tablename__ = 'users'

    telegram_id = Column(BigInteger, primary_key=True, autoincrement=False)
    # Student ID is now the primary human-readable identifier
    student_id = Column(String(50), nullable=True, index=True)

    # Relationship to the GroupMember association table
    groups = relationship("GroupMember", back_populates="user")

    # Relationship to photo logs
    photos = relationship("PhotoLog", back_populates="user")

    # Relationship to score logs (history of score changes)
    score_logs = relationship("ScoreLog", back_populates="user")

    def __repr__(self):
        return f"<User(id={self.telegram_id}, student_id='{self.student_id}')>"


class Group(Base):
    """
    Model for a Group.
    Score column removed; group score is now calculated dynamically.
    """
    __tablename__ = 'groups'

    id = Column(Integer, primary_key=True)
    group_code = Column(String(10), unique=True, nullable=False, index=True)

    # Relationship to the GroupMember association table
    members = relationship("GroupMember", back_populates="group")

    def __repr__(self):
        return f"<Group(id={self.id}, code='{self.group_code}')>"


class GroupMember(Base):
    """
    Association table linking Users and Groups.
    """
    __tablename__ = 'group_members'

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'), nullable=False)
    group_id = Column(Integer, ForeignKey('groups.id'), nullable=False)

    status = Column(Enum(MemberStatus), nullable=False, default=MemberStatus.PENDING)

    # Define relationships
    user = relationship("User", back_populates="groups")
    group = relationship("Group", back_populates="members")

    __table_args__ = (
        UniqueConstraint('user_id', 'group_id', name='_user_group_uc'),
    )

    def __repr__(self):
        return f"<GroupMember(user_id={self.user_id}, group_id={self.group_id}, status='{self.status.value}')>"


class ScoreLog(Base):
    """
    Model to log every score change.
    Tracks WHICH admin changed the score, for WHICH user, and by HOW MUCH.
    """
    __tablename__ = 'score_logs'

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'), nullable=False)  # Target User
    admin_id = Column(BigInteger, nullable=False)  # The Admin who made the change
    score_change = Column(Integer, nullable=False)  # e.g., +10 or -5
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="score_logs")


class LatestNews(Base):
    """
    Model to store the latest news.
    """
    __tablename__ = 'latest_news'

    id = Column(Integer, primary_key=True, default=1)
    file_id = Column(String(255), nullable=True)
    caption = Column(String(4096), nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), default=func.now())

    __table_args__ = (
        UniqueConstraint('id'),
    )


class PhotoLog(Base):
    """
    Model to log user photo submissions for rate-limiting.
    """
    __tablename__ = 'photo_logs'

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'), nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="photos")