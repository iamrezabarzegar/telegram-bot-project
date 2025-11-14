import datetime
import enum
from sqlalchemy import (
    create_engine, Column, Integer, String, BigInteger,
    ForeignKey, DateTime, func, UniqueConstraint, Enum
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class MemberStatus(enum.Enum):
    PENDING = 'pending'
    ACTIVE = 'active'


class User(Base):
    """
    Model for a Telegram User.
    """
    __tablename__ = 'users'

    telegram_id = Column(BigInteger, primary_key=True, autoincrement=False)
    student_id = Column(String(50), nullable=True)
    name = Column(String(100), nullable=True)
    family_name = Column(String(100), nullable=True)

    groups = relationship("GroupMember", back_populates="user")

    photos = relationship("PhotoLog", back_populates="user")

    def __repr__(self):
        return f"<User(id={self.telegram_id}, name='{self.name} {self.family_name}')>"


class Group(Base):
    """
    Model for a Group.
    """
    __tablename__ = 'groups'

    id = Column(Integer, primary_key=True)
    group_code = Column(String(10), unique=True, nullable=False, index=True)
    score = Column(Integer, default=0, nullable=False)

    members = relationship("GroupMember", back_populates="group")

    def __repr__(self):
        return f"<Group(id={self.id}, code='{self.group_code}', score={self.score})>"


class GroupMember(Base):
    """
    Association table linking Users and Groups.
    """
    __tablename__ = 'group_members'

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey('users.telegram_id'), nullable=False)
    group_id = Column(Integer, ForeignKey('groups.id'), nullable=False)

    status = Column(Enum(MemberStatus), nullable=False, default=MemberStatus.PENDING)

    user = relationship("User", back_populates="groups")
    group = relationship("Group", back_populates="members")

    __table_args__ = (
        UniqueConstraint('user_id', 'group_id', name='_user_group_uc'),
    )

    def __repr__(self):
        return f"<GroupMember(user_id={self.user_id}, group_id={self.group_id}, status='{self.status.value}')>"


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