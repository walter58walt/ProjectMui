from flask import Flask, request, jsonify, send_file
from flask_socketio import SocketIO
from flask_jwt_extended import JWTManager, jwt_required, get_jwt_identity
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import uuid
from datetime import datetime
import logging
from pathlib import Path

from config import Config
from database import init_db, get_session, Message
from auth import auth_bp
from models import UserModel, MessageModel
from socketio_events import register_socketio_events

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def create_app():
    """Application factory pattern"""
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize extensions
    cors = CORS(app, origins=app.config['CORS_ORIGINS'])
    jwt = JWTManager(app)
    socketio = SocketIO(
        app, 
        cors_allowed_origins="*",
        async_mode='threading',
        logger=True,
        engineio_logger=True,
        ping_timeout=60,
        ping_interval=25
    )
    
    # Initialize database
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    
    # Create upload directory
    upload_dir = Path(app.config['UPLOAD_FOLDER'])
    upload_dir.mkdir(exist_ok=True)
    logger.info(f"Upload directory created: {upload_dir}")
    
    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    
    # Register SocketIO events
    register_socketio_events(socketio, app)
    
    return app, socketio

# Create app instance
app, socketio = create_app()

def validate_file(filename, file_type):
    """Enhanced file validation"""
    if not filename or '.' not in filename:
        return False, "Invalid filename"
    
    extension = filename.rsplit('.', 1)[1].lower()
    allowed_extensions = app.config['ALLOWED_EXTENSIONS'].get(file_type, set())
    
    if extension not in allowed_extensions:
        return False, f"File type '{extension}' not allowed for {file_type}"
    
    return True, "Valid file"

def determine_file_type(filename):
    """Determine file type based on extension"""
    if not filename or '.' not in filename:
        return 'document'
    
    extension = filename.rsplit('.', 1)[1].lower()
    
    for file_type, extensions in app.config['ALLOWED_EXTENSIONS'].items():
        if extension in extensions:
            return file_type
    
    return 'document'

def format_user_data(user, exclude_current=None):
    """Format user data for API response"""
    if exclude_current and user.id == exclude_current:
        return None
    
    return {
        'id': user.id,
        'username': user.username,
        'is_online': user.is_online,
        'last_seen': user.last_seen.isoformat() if user.last_seen else None
    }

def format_message_data(message):
    """Format message data for API response"""
    message_data = {
        'id': message.id,
        'sender_id': message.sender_id,
        'receiver_id': message.receiver_id,
        'content': message.content,
        'message_type': message.message_type,
        'timestamp': message.timestamp.isoformat(),
        'is_read': message.is_read
    }
    
    # Add file information if present
    if message.file_path:
        message_data.update({
            'file_name': message.file_name,
            'file_size': message.file_size,
            'download_url': f'/api/download/{message.id}'
        })
    
    return message_data

# API Routes
@app.route('/api/users', methods=['GET'])
@jwt_required()
def get_users():
    """Get all users except current user"""
    try:
        current_user_id = int(get_jwt_identity())
        users = UserModel.get_all_users()
        
        users_data = []
        for user in users:
            user_data = format_user_data(user, exclude_current=current_user_id)
            if user_data:
                users_data.append(user_data)
        
        logger.info(f"Retrieved {len(users_data)} users for user {current_user_id}")
        return jsonify({'users': users_data}), 200
        
    except Exception as e:
        logger.error(f"Error retrieving users: {e}")
        return jsonify({'error': 'Failed to retrieve users'}), 500

@app.route('/api/messages/<int:user_id>', methods=['GET'])
@jwt_required()
def get_messages(user_id):
    """Get conversation messages with specific user"""
    try:
        current_user_id = int(get_jwt_identity())
        
        # Validate target user exists
        target_user = UserModel.get_user_by_id(user_id)
        if not target_user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get conversation messages
        messages = MessageModel.get_conversation(current_user_id, user_id)
        messages_data = [format_message_data(msg) for msg in messages]
        
        # Mark messages as read
        MessageModel.mark_messages_as_read(current_user_id, user_id)
        
        logger.info(f"Retrieved {len(messages_data)} messages for conversation {current_user_id}-{user_id}")
        return jsonify({'messages': messages_data}), 200
        
    except ValueError as e:
        logger.warning(f"Invalid user ID in get_messages: {e}")
        return jsonify({'error': 'Invalid user ID'}), 400
    except Exception as e:
        logger.error(f"Error retrieving messages: {e}")
        return jsonify({'error': 'Failed to retrieve messages'}), 500

@app.route('/api/upload', methods=['POST'])
@jwt_required()
def upload_file():
    """Handle file upload with improved validation and error handling"""
    try:
        current_user_id = int(get_jwt_identity())
        logger.info(f"File upload attempt by user {current_user_id}")
        
        # Validate request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        receiver_id = request.form.get('receiver_id')
        
        if not receiver_id:
            return jsonify({'error': 'Receiver ID required'}), 400
        
        if not file or file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Validate receiver exists
        receiver = UserModel.get_user_by_id(int(receiver_id))
        if not receiver:
            return jsonify({'error': 'Receiver not found'}), 404
        
        # Validate file
        file_type = determine_file_type(file.filename)
        is_valid, validation_message = validate_file(file.filename, file_type)
        
        if not is_valid:
            logger.warning(f"Invalid file upload attempt: {validation_message}")
            return jsonify({'error': validation_message}), 400
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > app.config['MAX_CONTENT_LENGTH']:
            return jsonify({'error': 'File too large'}), 413
        
        # Generate secure filename
        original_filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{original_filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        
        # Save file
        file.save(file_path)
        actual_file_size = os.path.getsize(file_path)
        
        logger.info(f"File saved: {file_path} ({actual_file_size} bytes)")
        
        # Create message record
        file_info = {
            'path': file_path,
            'name': original_filename,
            'size': actual_file_size
        }
        
        message = MessageModel.create_message(
            sender_id=current_user_id,
            receiver_id=int(receiver_id),
            message_type=file_type,
            file_info=file_info
        )
        
        # Emit message via WebSocket
        message_data = format_message_data(message)
        socketio.emit('new_message', message_data, room=f'user_{receiver_id}')
        
        logger.info(f"File message sent: {message.id} from {current_user_id} to {receiver_id}")
        
        return jsonify({
            'message': 'File uploaded successfully',
            'file_id': message.id,
            'file_type': file_type,
            'file_size': actual_file_size
        }), 200
        
    except ValueError as e:
        logger.warning(f"Invalid data in file upload: {e}")
        return jsonify({'error': 'Invalid request data'}), 400
    except Exception as e:
        logger.error(f"File upload error: {e}")
        return jsonify({'error': 'File upload failed'}), 500

@app.route('/api/download/<int:message_id>')
@jwt_required()
def download_file(message_id):
    """Download file with proper authorization and error handling"""
    try:
        current_user_id = int(get_jwt_identity())
        logger.info(f"File download attempt: message {message_id} by user {current_user_id}")
        
        # Get message
        message = MessageModel.get_message_by_id(message_id)
        if not message:
            logger.warning(f"Download attempt for non-existent message: {message_id}")
            return jsonify({'error': 'File not found'}), 404
        
        # Check authorization
        if message.sender_id != current_user_id and message.receiver_id != current_user_id:
            logger.warning(f"Unauthorized download attempt: user {current_user_id} for message {message_id}")
            return jsonify({'error': 'Access denied'}), 403
        
        # Check file exists
        if not message.file_path or not os.path.exists(message.file_path):
            logger.error(f"File not found on server: {message.file_path}")
            return jsonify({'error': 'File not found on server'}), 404
        
        logger.info(f"File download: {message.file_path} -> {message.file_name}")
        
        return send_file(
            message.file_path,
            as_attachment=True,
            download_name=message.file_name,
            mimetype='application/octet-stream'
        )
        
    except ValueError as e:
        logger.warning(f"Invalid message ID in download: {e}")
        return jsonify({'error': 'Invalid message ID'}), 400
    except Exception as e:
        logger.error(f"File download error: {e}")
        return jsonify({'error': 'Download failed'}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '2.0'
    }), 200

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(413)
def file_too_large(error):
    return jsonify({'error': 'File too large'}), 413

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({'error': 'Internal server error'}), 500

# Static file serving (for development)
@app.route('/')
def index():
    """Serve frontend index.html"""
    try:
        return send_file('frontend/index.html')
    except FileNotFoundError:
        return jsonify({'message': 'Chat API Server', 'status': 'running'}), 200

@app.route('/<path:path>')
def static_files(path):
    """Serve static frontend files"""
    try:
        return send_file(f'frontend/{path}')
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404

if __name__ == '__main__':
    logger.info("Starting Chat Application Server...")
    try:
        socketio.run(
            app, 
            host='0.0.0.0', 
            port=5000, 
            debug=True,
            use_reloader=False  # Disable reloader in production
        )
    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        raise