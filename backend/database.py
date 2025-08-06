from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Boolean, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, scoped_session
from sqlalchemy.pool import StaticPool
from datetime import datetime, timedelta
import logging
import os
from contextlib import contextmanager

logger = logging.getLogger(__name__)

Base = declarative_base()

class User(Base):
    """Enhanced User model with additional fields and indexes"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(254), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    is_online = Column(Boolean, default=False, index=True)
    last_seen = Column(DateTime, default=datetime.utcnow, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Profile information
    display_name = Column(String(100))
    avatar_url = Column(String(500))
    bio = Column(Text)
    timezone = Column(String(50))
    
    # Security and preferences
    is_active = Column(Boolean, default=True)
    email_verified = Column(Boolean, default=False)
    two_factor_enabled = Column(Boolean, default=False)
    last_login = Column(DateTime)
    login_count = Column(Integer, default=0)
    
    # Relations
    sent_messages = relationship(
        "Message", 
        foreign_keys="Message.sender_id", 
        back_populates="sender",
        cascade="all, delete-orphan",
        lazy='dynamic'
    )
    received_messages = relationship(
        "Message", 
        foreign_keys="Message.receiver_id", 
        back_populates="receiver",
        cascade="all, delete-orphan",
        lazy='dynamic'
    )
    initiated_calls = relationship(
        "CallSession", 
        foreign_keys="CallSession.caller_id", 
        back_populates="caller",
        cascade="all, delete-orphan"
    )
    received_calls = relationship(
        "CallSession", 
        foreign_keys="CallSession.receiver_id", 
        back_populates="receiver",
        cascade="all, delete-orphan"
    )
    
    def __repr__(self):
        return f'<User {self.username}>'
    
    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary"""
        data = {
            'id': self.id,
            'username': self.username,
            'display_name': self.display_name or self.username,
            'is_online': self.is_online,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'avatar_url': self.avatar_url,
            'bio': self.bio,
            'is_active': self.is_active
        }
        
        if include_sensitive:
            data.update({
                'email': self.email,
                'email_verified': self.email_verified,
                'two_factor_enabled': self.two_factor_enabled,
                'last_login': self.last_login.isoformat() if self.last_login else None,
                'login_count': self.login_count,
                'timezone': self.timezone
            })
        
        return data

class Message(Base):
    """Enhanced Message model with better indexing and features"""
    __tablename__ = 'messages'
    
    id = Column(Integer, primary_key=True)
    sender_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    receiver_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    content = Column(Text)
    message_type = Column(String(20), default='text', index=True)  # text, image, video, audio, document, etc.
    
    # File information
    file_path = Column(String(500))
    file_name = Column(String(255))
    file_size = Column(Integer)
    file_mime_type = Column(String(100))
    
    # Message metadata
    is_read = Column(Boolean, default=False, index=True)
    is_edited = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    edited_at = Column(DateTime)
    deleted_at = Column(DateTime)
    
    # Message features
    reply_to_id = Column(Integer, ForeignKey('messages.id'))
    thread_id = Column(Integer, index=True)  # For grouping related messages
    
    # Delivery tracking
    delivered_at = Column(DateTime)
    read_at = Column(DateTime)
    
    # Relations
    sender = relationship("User", foreign_keys=[sender_id], back_populates="sent_messages")
    receiver = relationship("User", foreign_keys=[receiver_id], back_populates="received_messages")
    reply_to = relationship("Message", remote_side=[id], backref="replies")
    
    # Indexes for better performance
    __table_args__ = (
        Index('idx_conversation', 'sender_id', 'receiver_id', 'timestamp'),
        Index('idx_unread_messages', 'receiver_id', 'is_read', 'timestamp'),
        Index('idx_user_messages', 'sender_id', 'timestamp'),
    )
    
    def __repr__(self):
        return f'<Message {self.id}: {self.sender_id} -> {self.receiver_id}>'
    
    def to_dict(self):
        """Convert message to dictionary"""
        return {
            'id': self.id,
            'sender_id': self.sender_id,
            'receiver_id': self.receiver_id,
            'content': self.content,
            'message_type': self.message_type,
            'file_path': self.file_path,
            'file_name': self.file_name,
            'file_size': self.file_size,
            'file_mime_type': self.file_mime_type,
            'is_read': self.is_read,
            'is_edited': self.is_edited,
            'is_deleted': self.is_deleted,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'edited_at': self.edited_at.isoformat() if self.edited_at else None,
            'reply_to_id': self.reply_to_id,
            'thread_id': self.thread_id,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None,
            'read_at': self.read_at.isoformat() if self.read_at else None
        }

class CallSession(Base):
    """Enhanced CallSession model for tracking calls"""
    __tablename__ = 'call_sessions'
    
    id = Column(Integer, primary_key=True)
    caller_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    receiver_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    call_type = Column(String(10), nullable=False)  # audio, video
    status = Column(String(20), default='pending', index=True)  # pending, ringing, active, ended, rejected, missed
    
    # Timing information
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime)
    answered_at = Column(DateTime)
    ended_at = Column(DateTime)
    duration = Column(Integer)  # Duration in seconds
    
    # Call quality metrics
    quality_rating = Column(Integer)  # 1-5 stars
    connection_quality = Column(String(20))  # poor, fair, good, excellent
    
    # Technical information
    end_reason = Column(String(50))  # normal, timeout, error, network_issue, etc.
    caller_user_agent = Column(String(500))
    receiver_user_agent = Column(String(500))
    
    # Relations
    caller = relationship("User", foreign_keys=[caller_id], back_populates="initiated_calls")
    receiver = relationship("User", foreign_keys=[receiver_id], back_populates="received_calls")
    
    # Indexes
    __table_args__ = (
        Index('idx_user_calls', 'caller_id', 'created_at'),
        Index('idx_call_history', 'receiver_id', 'created_at'),
        Index('idx_active_calls', 'status', 'created_at'),
    )
    
    def __repr__(self):
        return f'<CallSession {self.id}: {self.caller_id} -> {self.receiver_id} ({self.status})>'
    
    def to_dict(self):
        """Convert call session to dictionary"""
        return {
            'id': self.id,
            'caller_id': self.caller_id,
            'receiver_id': self.receiver_id,
            'call_type': self.call_type,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'answered_at': self.answered_at.isoformat() if self.answered_at else None,
            'ended_at': self.ended_at.isoformat() if self.ended_at else None,
            'duration': self.duration,
            'quality_rating': self.quality_rating,
            'connection_quality': self.connection_quality,
            'end_reason': self.end_reason
        }

class UserSession(Base):
    """Track user sessions for better security and analytics"""
    __tablename__ = 'user_sessions'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    session_token = Column(String(255), unique=True, nullable=False, index=True)
    ip_address = Column(String(45))  # Support both IPv4 and IPv6
    user_agent = Column(String(500))
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    last_activity = Column(DateTime, default=datetime.utcnow, index=True)
    expires_at = Column(DateTime, index=True)
    
    # Relations
    user = relationship("User", backref="sessions")
    
    def __repr__(self):
        return f'<UserSession {self.id}: User {self.user_id}>'

# Database configuration
DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///messaging.db')

# Create engine with appropriate settings
def create_database_engine():
    """Create database engine with optimized settings"""
    engine_kwargs = {
        'echo': os.environ.get('DATABASE_ECHO', 'false').lower() == 'true',
        'future': True
    }
    
    if DATABASE_URL.startswith('sqlite'):
        # SQLite-specific settings
        engine_kwargs.update({
            'poolclass': StaticPool,
            'connect_args': {
                'check_same_thread': False,
                'timeout': 30,
                'isolation_level': None  # Autocommit mode
            }
        })
    else:
        # PostgreSQL/MySQL settings
        pool_size = int(os.environ.get('DATABASE_POOL_SIZE', 10))
        max_overflow = int(os.environ.get('DATABASE_MAX_OVERFLOW', 20))
        pool_timeout = int(os.environ.get('DATABASE_POOL_TIMEOUT', 30))
        pool_recycle = int(os.environ.get('DATABASE_POOL_RECYCLE', 3600))
        
        engine_kwargs.update({
            'pool_size': pool_size,
            'max_overflow': max_overflow,
            'pool_timeout': pool_timeout,
            'pool_recycle': pool_recycle,
            'pool_pre_ping': True
        })
    
    return create_engine(DATABASE_URL, **engine_kwargs)

# Global engine and session factory
engine = create_database_engine()
SessionFactory = sessionmaker(bind=engine)
Session = scoped_session(SessionFactory)

def init_db():
    """Initialize database with all tables"""
    try:
        logger.info("Initializing database...")
        Base.metadata.create_all(engine)
        logger.info("Database initialized successfully")
        return engine
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise

def get_session():
    """Get a new database session"""
    return SessionFactory()

@contextmanager
def get_db_session():
    """Context manager for database sessions with automatic cleanup"""
    session = SessionFactory()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Database session error: {e}")
        raise
    finally:
        session.close()

def close_db_session():
    """Close the scoped session"""
    Session.remove()

def reset_database():
    """Reset database (drop and recreate all tables) - USE WITH CAUTION"""
    try:
        logger.warning("Resetting database - all data will be lost!")
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        logger.info("Database reset completed")
    except Exception as e:
        logger.error(f"Failed to reset database: {e}")
        raise

def get_database_stats():
    """Get basic database statistics"""
    try:
        with get_db_session() as session:
            stats = {
                'users': session.query(User).count(),
                'active_users': session.query(User).filter(User.is_active == True).count(),
                'online_users': session.query(User).filter(User.is_online == True).count(),
                'total_messages': session.query(Message).count(),
                'unread_messages': session.query(Message).filter(Message.is_read == False).count(),
                'total_calls': session.query(CallSession).count(),
                'active_calls': session.query(CallSession).filter(CallSession.status == 'active').count()
            }
            return stats
    except Exception as e:
        logger.error(f"Failed to get database stats: {e}")
        return {}

def cleanup_old_sessions(days=30):
    """Clean up old inactive sessions"""
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        with get_db_session() as session:
            deleted_count = session.query(UserSession).filter(
                UserSession.last_activity < cutoff_date,
                UserSession.is_active == False
            ).delete()
            logger.info(f"Cleaned up {deleted_count} old sessions")
            return deleted_count
    except Exception as e:
        logger.error(f"Failed to cleanup old sessions: {e}")
        return 0

def cleanup_old_messages(days=365):
    """Clean up old deleted messages"""
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        with get_db_session() as session:
            deleted_count = session.query(Message).filter(
                Message.deleted_at < cutoff_date,
                Message.is_deleted == True
            ).delete()
            logger.info(f"Cleaned up {deleted_count} old deleted messages")
            return deleted_count
    except Exception as e:
        logger.error(f"Failed to cleanup old messages: {e}")
        return 0

# Health check function
def check_database_health():
    """Check database connectivity and basic operations"""
    try:
        with get_db_session() as session:
            # Test basic query
            session.query(User).first()
            return True, "Database is healthy"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False, str(e)