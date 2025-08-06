from flask_socketio import emit, join_room, leave_room, disconnect
from flask_jwt_extended import decode_token
from flask import request
from models import UserModel, MessageModel
from database import get_db_session, CallSession, Message
from datetime import datetime, timedelta
import logging
import json

logger = logging.getLogger(__name__)

# Connection management
active_connections = {}
active_calls = {}
typing_users = {}

# Call timeout settings
CALL_TIMEOUT_SECONDS = 30
MAX_CALL_DURATION_MINUTES = 60

def register_socketio_events(socketio, app):
    """Register all SocketIO event handlers"""
    
    @socketio.on('connect')
    def on_connect(auth):
        """Enhanced connection handling with better authentication"""
        try:
            # Validate authentication
            if not auth or 'token' not in auth:
                logger.warning(f"Connection refused - missing token from {request.remote_addr}")
                emit('error', {'message': 'Authentication required'})
                disconnect()
                return False
            
            # Decode and validate JWT token
            with app.app_context():
                try:
                    decoded_token = decode_token(auth['token'])
                    user_id = int(decoded_token['sub'])
                    username = decoded_token.get('username', 'Unknown')
                except Exception as e:
                    logger.error(f"Token validation failed: {e}")
                    emit('error', {'message': 'Invalid token'})
                    disconnect()
                    return False
            
            # Verify user exists and is active
            user = UserModel.get_user_by_id(user_id)
            if not user or not user.is_active:
                logger.warning(f"Connection refused - inactive user {user_id}")
                emit('error', {'message': 'User account inactive'})
                disconnect()
                return False
            
            # Store connection info
            connection_info = {
                'user_id': user_id,
                'username': username,
                'connected_at': datetime.utcnow(),
                'ip_address': request.remote_addr,
                'user_agent': request.headers.get('User-Agent', 'Unknown')
            }
            active_connections[request.sid] = connection_info
            
            # Join personal room
            join_room(f'user_{user_id}')
            
            # Update user online status
            UserModel.update_online_status(user_id, True)
            
            # Broadcast user online status
            emit('user_status', {
                'user_id': user_id,
                'username': username,
                'is_online': True,
                'connected_at': connection_info['connected_at'].isoformat()
            }, broadcast=True, include_self=False)
            
            # Send connection confirmation
            emit('connected', {
                'message': 'Connected successfully',
                'user_id': user_id,
                'server_time': datetime.utcnow().isoformat()
            })
            
            logger.info(f"User {username} ({user_id}) connected from {request.remote_addr}")
            
        except Exception as e:
            logger.error(f"Connection error: {e}")
            emit('error', {'message': 'Connection failed'})
            disconnect()
    
    @socketio.on('disconnect')
    def on_disconnect():
        """Enhanced disconnection handling with cleanup"""
        try:
            connection_info = active_connections.get(request.sid)
            
            if not connection_info:
                return
            
            user_id = connection_info['user_id']
            username = connection_info['username']
            
            # Clean up connection
            del active_connections[request.sid]
            
            # Leave personal room
            leave_room(f'user_{user_id}')
            
            # Clean up typing status
            if user_id in typing_users:
                del typing_users[user_id]
            
            # Handle active calls
            if user_id in active_calls:
                call_info = active_calls[user_id]
                other_user_id = (call_info['caller_id'] 
                               if call_info['receiver_id'] == user_id 
                               else call_info['receiver_id'])
                
                # Notify other user and end call
                emit('call_ended', {
                    'reason': 'user_disconnected',
                    'ended_by': user_id
                }, room=f'user_{other_user_id}')
                
                # Update call session in database
                end_call_session(call_info.get('session_id'), 'disconnection')
                
                # Clean up call state
                if other_user_id in active_calls:
                    del active_calls[other_user_id]
                del active_calls[user_id]
            
            # Update user offline status
            UserModel.update_online_status(user_id, False)
            
            # Broadcast user offline status
            emit('user_status', {
                'user_id': user_id,
                'username': username,
                'is_online': False,
                'disconnected_at': datetime.utcnow().isoformat()
            }, broadcast=True, include_self=False)
            
            # Calculate session duration
            session_duration = datetime.utcnow() - connection_info['connected_at']
            
            logger.info(f"User {username} ({user_id}) disconnected after {session_duration}")
            
        except Exception as e:
            logger.error(f"Disconnection error: {e}")
    
    @socketio.on('send_message')
    def on_send_message(data):
        """Enhanced message sending with validation and delivery tracking"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                emit('error', {'message': 'Not authenticated'})
                return
            
            sender_id = connection_info['user_id']
            
            # Validate message data
            if not data or not isinstance(data, dict):
                emit('error', {'message': 'Invalid message data'})
                return
            
            receiver_id = data.get('receiver_id')
            content = data.get('content', '').strip()
            reply_to_id = data.get('reply_to_id')
            
            if not receiver_id:
                emit('error', {'message': 'Receiver ID required'})
                return
            
            if not content:
                emit('error', {'message': 'Message content required'})
                return
            
            # Validate content length
            from config import Config
            if len(content) > Config.MAX_MESSAGE_LENGTH:
                emit('error', {'message': f'Message too long (max {Config.MAX_MESSAGE_LENGTH} characters)'})
                return
            
            # Verify receiver exists
            receiver = UserModel.get_user_by_id(receiver_id)
            if not receiver or not receiver.is_active:
                emit('error', {'message': 'Recipient not found or inactive'})
                return
            
            # Create message in database
            try:
                with get_db_session() as session:
                    message = MessageModel.create_message(
                        sender_id=sender_id,
                        receiver_id=receiver_id,
                        content=content,
                        reply_to_id=reply_to_id,
                        session=session
                    )
                    
                    # Mark as delivered if receiver is online
                    if receiver_id in [conn['user_id'] for conn in active_connections.values()]:
                        message.delivered_at = datetime.utcnow()
                        session.commit()
                    
                    message_data = {
                        'id': message.id,
                        'sender_id': message.sender_id,
                        'receiver_id': message.receiver_id,
                        'content': message.content,
                        'message_type': message.message_type,
                        'timestamp': message.timestamp.isoformat(),
                        'is_read': message.is_read,
                        'reply_to_id': message.reply_to_id,
                        'delivered_at': message.delivered_at.isoformat() if message.delivered_at else None,
                        'sender_username': connection_info['username']
                    }
            
            except Exception as e:
                logger.error(f"Database error creating message: {e}")
                emit('error', {'message': 'Failed to send message'})
                return
            
            # Send to receiver
            emit('new_message', message_data, room=f'user_{receiver_id}')
            
            # Confirm to sender
            emit('message_sent', {
                'message_id': message.id,
                'timestamp': message_data['timestamp'],
                'delivered': message.delivered_at is not None
            })
            
            logger.info(f"Message sent: {sender_id} -> {receiver_id} (ID: {message.id})")
            
        except Exception as e:
            logger.error(f"Send message error: {e}")
            emit('error', {'message': 'Failed to send message'})
    
    @socketio.on('mark_read')
    def on_mark_read(data):
        """Mark messages as read with enhanced tracking"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                emit('error', {'message': 'Not authenticated'})
                return
            
            user_id = connection_info['user_id']
            message_ids = data.get('message_ids', [])
            sender_id = data.get('sender_id')
            
            if not message_ids or not sender_id:
                emit('error', {'message': 'Message IDs and sender ID required'})
                return
            
            # Mark messages as read in database
            try:
                with get_db_session() as session:
                    messages = session.query(Message).filter(
                        Message.id.in_(message_ids),
                        Message.receiver_id == user_id,
                        Message.sender_id == sender_id
                    ).all()
                    
                    read_count = 0
                    for message in messages:
                        if not message.is_read:
                            message.is_read = True
                            message.read_at = datetime.utcnow()
                            read_count += 1
                    
                    session.commit()
                    
                    if read_count > 0:
                        # Notify sender about read receipts
                        emit('messages_read', {
                            'message_ids': [msg.id for msg in messages if msg.is_read],
                            'read_by': user_id,
                            'read_at': datetime.utcnow().isoformat()
                        }, room=f'user_{sender_id}')
                    
                    logger.info(f"Marked {read_count} messages as read for user {user_id}")
            
            except Exception as e:
                logger.error(f"Database error marking messages as read: {e}")
                emit('error', {'message': 'Failed to mark messages as read'})
                
        except Exception as e:
            logger.error(f"Mark read error: {e}")
            emit('error', {'message': 'Failed to mark messages as read'})
    
    @socketio.on('typing')
    def on_typing(data):
        """Enhanced typing indicator with timeout management"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                return
            
            sender_id = connection_info['user_id']
            receiver_id = data.get('receiver_id')
            is_typing = data.get('is_typing', False)
            
            if not receiver_id:
                return
            
            # Update typing status
            if is_typing:
                typing_users[sender_id] = {
                    'receiver_id': receiver_id,
                    'started_at': datetime.utcnow()
                }
            else:
                typing_users.pop(sender_id, None)
            
            # Notify receiver
            emit('user_typing', {
                'user_id': sender_id,
                'username': connection_info['username'],
                'is_typing': is_typing
            }, room=f'user_{receiver_id}')
            
        except Exception as e:
            logger.error(f"Typing indicator error: {e}")
    
    @socketio.on('start_call')
    def on_start_call(data):
        """Enhanced call initiation with session tracking"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                emit('error', {'message': 'Not authenticated'})
                return
            
            caller_id = connection_info['user_id']
            receiver_id = data.get('receiver_id')
            call_type = data.get('call_type', 'audio')
            
            if not receiver_id:
                emit('error', {'message': 'Receiver ID required'})
                return
            
            if call_type not in ['audio', 'video']:
                emit('error', {'message': 'Invalid call type'})
                return
            
            # Check if users are already in a call
            if caller_id in active_calls or receiver_id in active_calls:
                emit('call_error', {'message': 'User already in a call'})
                return
            
            # Verify receiver exists and is online
            receiver = UserModel.get_user_by_id(receiver_id)
            if not receiver:
                emit('call_error', {'message': 'User not found'})
                return
            
            receiver_online = receiver_id in [conn['user_id'] for conn in active_connections.values()]
            if not receiver_online:
                emit('call_error', {'message': 'User is offline'})
                return
            
            # Create call session in database
            try:
                with get_db_session() as session:
                    call_session = CallSession(
                        caller_id=caller_id,
                        receiver_id=receiver_id,
                        call_type=call_type,
                        status='ringing',
                        caller_user_agent=connection_info.get('user_agent')
                    )
                    session.add(call_session)
                    session.commit()
                    
                    call_info = {
                        'session_id': call_session.id,
                        'caller_id': caller_id,
                        'receiver_id': receiver_id,
                        'call_type': call_type,
                        'status': 'ringing',
                        'created_at': datetime.utcnow()
                    }
                    
                    active_calls[caller_id] = call_info
                    active_calls[receiver_id] = call_info
            
            except Exception as e:
                logger.error(f"Database error creating call session: {e}")
                emit('call_error', {'message': 'Failed to initiate call'})
                return
            
            # Notify receiver
            emit('incoming_call', {
                'caller_id': caller_id,
                'caller_name': connection_info['username'],
                'call_type': call_type,
                'session_id': call_session.id
            }, room=f'user_{receiver_id}')
            
            # Confirm to caller
            emit('call_initiated', {
                'receiver_id': receiver_id,
                'session_id': call_session.id
            })
            
            # Set call timeout
            def call_timeout():
                if caller_id in active_calls and active_calls[caller_id]['status'] == 'ringing':
                    end_call_session(call_session.id, 'timeout')
                    emit('call_timeout', {}, room=f'user_{caller_id}')
                    emit('call_missed', {
                        'caller_id': caller_id,
                        'caller_name': connection_info['username']
                    }, room=f'user_{receiver_id}')
                    
                    # Clean up
                    active_calls.pop(caller_id, None)
                    active_calls.pop(receiver_id, None)
            
            socketio.start_background_task(lambda: socketio.sleep(CALL_TIMEOUT_SECONDS) or call_timeout())
            
            logger.info(f"Call initiated: {caller_id} -> {receiver_id} ({call_type})")
            
        except Exception as e:
            logger.error(f"Start call error: {e}")
            emit('call_error', {'message': 'Failed to start call'})
    
    @socketio.on('answer_call')
    def on_answer_call(data):
        """Enhanced call answering with WebRTC setup"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                emit('error', {'message': 'Not authenticated'})
                return
            
            user_id = connection_info['user_id']
            session_id = data.get('session_id')
            
            if user_id not in active_calls:
                emit('call_error', {'message': 'No incoming call'})
                return
            
            call_info = active_calls[user_id]
            caller_id = call_info['caller_id']
            receiver_id = call_info['receiver_id']
            
            if user_id != receiver_id:
                emit('call_error', {'message': 'Not authorized to answer this call'})
                return
            
            # Update call status
            call_info['status'] = 'active'
            call_info['answered_at'] = datetime.utcnow()
            active_calls[caller_id] = call_info
            active_calls[receiver_id] = call_info
            
            # Update database
            try:
                with get_db_session() as session:
                    call_session = session.query(CallSession).filter_by(id=session_id).first()
                    if call_session:
                        call_session.status = 'active'
                        call_session.answered_at = datetime.utcnow()
                        call_session.receiver_user_agent = connection_info.get('user_agent')
                        session.commit()
            except Exception as e:
                logger.error(f"Database error updating call session: {e}")
            
            # Notify both parties
            emit('call_answered', {
                'session_id': session_id,
                'answered_by': user_id
            }, room=f'user_{caller_id}')
            
            emit('call_active', {
                'session_id': session_id,
                'other_user_id': caller_id
            }, room=f'user_{receiver_id}')
            
            logger.info(f"Call answered: session {session_id}")
            
        except Exception as e:
            logger.error(f"Answer call error: {e}")
            emit('call_error', {'message': 'Failed to answer call'})
    
    @socketio.on('reject_call')
    def on_reject_call(data):
        """Enhanced call rejection"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                return
            
            user_id = connection_info['user_id']
            
            if user_id not in active_calls:
                return
            
            call_info = active_calls[user_id]
            session_id = call_info.get('session_id')
            caller_id = call_info['caller_id']
            receiver_id = call_info['receiver_id']
            
            # End call session
            end_call_session(session_id, 'rejected')
            
            # Notify caller
            emit('call_rejected', {
                'rejected_by': user_id,
                'session_id': session_id
            }, room=f'user_{caller_id}')
            
            # Clean up
            active_calls.pop(caller_id, None)
            active_calls.pop(receiver_id, None)
            
            logger.info(f"Call rejected: session {session_id}")
            
        except Exception as e:
            logger.error(f"Reject call error: {e}")
    
    @socketio.on('end_call')
    def on_end_call(data):
        """Enhanced call ending with duration tracking"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                return
            
            user_id = connection_info['user_id']
            
            if user_id not in active_calls:
                return
            
            call_info = active_calls[user_id]
            session_id = call_info.get('session_id')
            caller_id = call_info['caller_id']
            receiver_id = call_info['receiver_id']
            other_user_id = caller_id if user_id == receiver_id else receiver_id
            
            # Calculate duration if call was active
            duration = None
            if call_info.get('answered_at'):
                duration = int((datetime.utcnow() - call_info['answered_at']).total_seconds())
            
            # End call session
            end_call_session(session_id, 'normal', duration)
            
            # Notify other user
            emit('call_ended', {
                'ended_by': user_id,
                'session_id': session_id,
                'duration': duration
            }, room=f'user_{other_user_id}')
            
            # Clean up
            active_calls.pop(caller_id, None)
            active_calls.pop(receiver_id, None)
            
            logger.info(f"Call ended: session {session_id}, duration: {duration}s")
            
        except Exception as e:
            logger.error(f"End call error: {e}")
    
    # WebRTC signaling events
    @socketio.on('webrtc_offer')
    def on_webrtc_offer(data):
        """Handle WebRTC offer"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                return
            
            sender_id = connection_info['user_id']
            receiver_id = data.get('receiver_id')
            offer = data.get('offer')
            
            if not receiver_id or not offer:
                emit('error', {'message': 'Invalid WebRTC offer data'})
                return
            
            emit('webrtc_offer', {
                'sender_id': sender_id,
                'offer': offer
            }, room=f'user_{receiver_id}')
            
        except Exception as e:
            logger.error(f"WebRTC offer error: {e}")
    
    @socketio.on('webrtc_answer')
    def on_webrtc_answer(data):
        """Handle WebRTC answer"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                return
            
            sender_id = connection_info['user_id']
            receiver_id = data.get('receiver_id')
            answer = data.get('answer')
            
            if not receiver_id or not answer:
                emit('error', {'message': 'Invalid WebRTC answer data'})
                return
            
            emit('webrtc_answer', {
                'sender_id': sender_id,
                'answer': answer
            }, room=f'user_{receiver_id}')
            
        except Exception as e:
            logger.error(f"WebRTC answer error: {e}")
    
    @socketio.on('webrtc_ice_candidate')
    def on_webrtc_ice_candidate(data):
        """Handle WebRTC ICE candidate"""
        try:
            connection_info = active_connections.get(request.sid)
            if not connection_info:
                return
            
            sender_id = connection_info['user_id']
            receiver_id = data.get('receiver_id')
            candidate = data.get('candidate')
            
            if not receiver_id or not candidate:
                emit('error', {'message': 'Invalid ICE candidate data'})
                return
            
            emit('webrtc_ice_candidate', {
                'sender_id': sender_id,
                'candidate': candidate
            }, room=f'user_{receiver_id}')
            
        except Exception as e:
            logger.error(f"WebRTC ICE candidate error: {e}")
    
    # Utility functions
    def end_call_session(session_id, end_reason, duration=None):
        """End call session in database"""
        try:
            with get_db_session() as session:
                call_session = session.query(CallSession).filter_by(id=session_id).first()
                if call_session:
                    call_session.status = 'ended'
                    call_session.ended_at = datetime.utcnow()
                    call_session.end_reason = end_reason
                    if duration is not None:
                        call_session.duration = duration
                    session.commit()
        except Exception as e:
            logger.error(f"Error ending call session {session_id}: {e}")
    
    # Background task to clean up stale typing indicators
    def cleanup_typing_indicators():
        """Clean up old typing indicators"""
        try:
            cutoff_time = datetime.utcnow() - timedelta(seconds=10)
            stale_users = [
                user_id for user_id, info in typing_users.items()
                if info['started_at'] < cutoff_time
            ]
            
            for user_id in stale_users:
                info = typing_users.pop(user_id)
                emit('user_typing', {
                    'user_id': user_id,
                    'is_typing': False
                }, room=f'user_{info["receiver_id"]}')
                
        except Exception as e:
            logger.error(f"Cleanup typing indicators error: {e}")
    
    # Start background task for cleanup
    socketio.start_background_task(lambda: cleanup_typing_indicators())
    
    return socketio