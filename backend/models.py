from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import logging
from database import get_session, User, Message

logger = logging.getLogger(__name__)

class UserModel:
    @staticmethod
    def create_user(username, email, password):
        """Create a new user with proper error handling"""
        session = get_session()
        try:
            # Check if user already exists
            existing_user = session.query(User).filter(
                (User.username == username) | (User.email == email)
            ).first()
            
            if existing_user:
                if existing_user.username == username:
                    raise ValueError("Username already exists")
                if existing_user.email == email:
                    raise ValueError("Email already exists")
            
            # Create new user
            password_hash = generate_password_hash(password)
            new_user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                is_online=False,
                last_seen=datetime.utcnow(),
                created_at=datetime.utcnow()
            )
            
            session.add(new_user)
            session.commit()
            
            logger.info(f"New user created: {username} (ID: {new_user.id})")
            return new_user.id
            
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Database error creating user: {e}")
            raise Exception("Database error occurred")
        except Exception as e:
            session.rollback()
            logger.error(f"Error creating user: {e}")
            raise
        finally:
            session.close()
    
    @staticmethod
    def authenticate_user(username, password):
        """Authenticate user with username/email and password"""
        session = get_session()
        try:
            user = session.query(User).filter(
                (User.username == username) | (User.email == username)
            ).first()
            
            if user and check_password_hash(user.password_hash, password):
                logger.info(f"User authenticated: {username}")
                return user
            
            logger.warning(f"Failed authentication attempt for: {username}")
            return None
            
        except SQLAlchemyError as e:
            logger.error(f"Database error during authentication: {e}")
            return None
        except Exception as e:
            logger.error(f"Error during authentication: {e}")
            return None
        finally:
            session.close()
    
    @staticmethod
    def get_user_by_id(user_id):
        """Get user by ID"""
        session = get_session()
        try:
            user = session.query(User).filter(User.id == int(user_id)).first()
            return user
        except Exception as e:
            logger.error(f"Error getting user by ID {user_id}: {e}")
            return None
        finally:
            session.close()
    
    @staticmethod
    def get_all_users():
        """Get all users"""
        session = get_session()
        try:
            users = session.query(User).all()
            return users
        except Exception as e:
            logger.error(f"Error getting all users: {e}")
            return []
        finally:
            session.close()
    
    @staticmethod
    def update_online_status(user_id, is_online):
        """Update user online status"""
        session = get_session()
        try:
            user = session.query(User).filter(User.id == int(user_id)).first()
            if user:
                user.is_online = is_online
                if not is_online:
                    user.last_seen = datetime.utcnow()
                session.commit()
                logger.info(f"Updated online status for user {user_id}: {is_online}")
                return True
            return False
        except Exception as e:
            session.rollback()
            logger.error(f"Error updating online status for user {user_id}: {e}")
            return False
        finally:
            session.close()

class MessageModel:
    @staticmethod
    def create_message(sender_id, receiver_id, content=None, message_type='text', file_info=None, reply_to_id=None, session=None):
        """Create a new message with proper error handling"""
        should_close_session = session is None
        if session is None:
            session = get_session()
        
        try:
            # Validate users exist
            sender = session.query(User).filter(User.id == int(sender_id)).first()
            receiver = session.query(User).filter(User.id == int(receiver_id)).first()
            
            if not sender:
                raise ValueError(f"Sender with ID {sender_id} not found")
            if not receiver:
                raise ValueError(f"Receiver with ID {receiver_id} not found")
            
            # Create message
            message = Message(
                sender_id=int(sender_id),
                receiver_id=int(receiver_id),
                content=content,
                message_type=message_type,
                is_read=False,
                timestamp=datetime.utcnow(),
                reply_to_id=reply_to_id
            )
            
            # Add file information if provided
            if file_info:
                message.file_path = file_info.get('path')
                message.file_name = file_info.get('name')
                message.file_size = file_info.get('size')
            
            session.add(message)
            session.commit()
            
            logger.info(f"Message created: {sender_id} -> {receiver_id} (Type: {message_type})")
            return message
            
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Database error creating message: {e}")
            raise Exception("Database error occurred")
        except Exception as e:
            session.rollback()
            logger.error(f"Error creating message: {e}")
            raise
        finally:
            if should_close_session:
                session.close()
    
    @staticmethod
    def get_conversation(user1_id, user2_id, limit=50):
        """Get conversation between two users"""
        session = get_session()
        try:
            messages = session.query(Message).filter(
                ((Message.sender_id == int(user1_id)) & (Message.receiver_id == int(user2_id))) |
                ((Message.sender_id == int(user2_id)) & (Message.receiver_id == int(user1_id)))
            ).order_by(Message.timestamp.asc()).limit(limit).all()
            
            logger.info(f"Retrieved {len(messages)} messages for conversation {user1_id}-{user2_id}")
            return messages
            
        except Exception as e:
            logger.error(f"Error getting conversation {user1_id}-{user2_id}: {e}")
            return []
        finally:
            session.close()
    
    @staticmethod
    def mark_messages_as_read(receiver_id, sender_id):
        """Mark messages as read"""
        session = get_session()
        try:
            messages = session.query(Message).filter(
                (Message.receiver_id == int(receiver_id)) & 
                (Message.sender_id == int(sender_id)) & 
                (Message.is_read == False)
            ).all()
            
            for message in messages:
                message.is_read = True
                message.read_at = datetime.utcnow()
            
            session.commit()
            logger.info(f"Marked {len(messages)} messages as read for {receiver_id} from {sender_id}")
            return len(messages)
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error marking messages as read: {e}")
            return 0
        finally:
            session.close()
    
    @staticmethod
    def get_message_by_id(message_id):
        """Get message by ID"""
        session = get_session()
        try:
            message = session.query(Message).filter(Message.id == int(message_id)).first()
            return message
        except Exception as e:
            logger.error(f"Error getting message by ID {message_id}: {e}")
            return None
        finally:
            session.close()