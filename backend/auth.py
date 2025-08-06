from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, get_jwt
from models import UserModel
import re
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)

# Simple rate limiting storage (in production, use Redis or similar)
login_attempts = {}
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)

def validate_email(email):
    """Enhanced email validation"""
    if not email or len(email) > 254:
        return False
    
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_username(username):
    """Enhanced username validation"""
    if not username or len(username) < 3 or len(username) > 50:
        return False, "Username must be between 3 and 50 characters"
    
    # Allow alphanumeric, underscore, and hyphen
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return False, "Username can only contain letters, numbers, underscores, and hyphens"
    
    return True, "Valid username"

def validate_password(password):
    """Enhanced password validation"""
    if not password:
        return False, "Password is required"
    
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    if len(password) > 128:
        return False, "Password is too long"
    
    # Check for at least one uppercase, one lowercase, and one number
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    
    return True, "Valid password"

def is_rate_limited(identifier):
    """Check if an identifier (IP/username) is rate limited"""
    if identifier not in login_attempts:
        return False
    
    attempts = login_attempts[identifier]
    if attempts['count'] >= MAX_LOGIN_ATTEMPTS:
        if datetime.utcnow() < attempts['locked_until']:
            return True
        else:
            # Reset after lockout period
            del login_attempts[identifier]
    
    return False

def record_login_attempt(identifier, success=False):
    """Record a login attempt"""
    if success:
        # Reset attempts on successful login
        if identifier in login_attempts:
            del login_attempts[identifier]
        return
    
    if identifier not in login_attempts:
        login_attempts[identifier] = {'count': 0, 'locked_until': None}
    
    login_attempts[identifier]['count'] += 1
    
    if login_attempts[identifier]['count'] >= MAX_LOGIN_ATTEMPTS:
        login_attempts[identifier]['locked_until'] = datetime.utcnow() + LOCKOUT_DURATION
        logger.warning(f"Rate limit triggered for {identifier}")

@auth_bp.route('/register', methods=['POST'])
def register():
    """Enhanced user registration with comprehensive validation"""
    try:
        # Get and validate JSON data
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        username = data.get('username', '').strip()
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        
        # Validate username
        is_valid_username, username_message = validate_username(username)
        if not is_valid_username:
            logger.warning(f"Registration failed - invalid username: {username}")
            return jsonify({'error': username_message}), 400
        
        # Validate email
        if not validate_email(email):
            logger.warning(f"Registration failed - invalid email: {email}")
            return jsonify({'error': 'Please provide a valid email address'}), 400
        
        # Validate password
        is_valid_password, password_message = validate_password(password)
        if not is_valid_password:
            logger.warning(f"Registration failed - invalid password for user: {username}")
            return jsonify({'error': password_message}), 400
        
        # Create user
        try:
            user_id = UserModel.create_user(username, email, password)
            
            # Create access token
            access_token = create_access_token(
                identity=str(user_id),
                expires_delta=timedelta(days=1)
            )
            
            logger.info(f"User registered successfully: {username} (ID: {user_id})")
            
            return jsonify({
                'message': 'User created successfully',
                'access_token': access_token,
                'user': {
                    'id': user_id,
                    'username': username,
                    'email': email
                }
            }), 201
            
        except ValueError as e:
            logger.warning(f"Registration failed - {str(e)}: {username}")
            return jsonify({'error': str(e)}), 409
        except Exception as e:
            logger.error(f"Registration error for {username}: {e}")
            return jsonify({'error': 'Registration failed. Please try again.'}), 500
        
    except Exception as e:
        logger.error(f"Registration request error: {e}")
        return jsonify({'error': 'Invalid request format'}), 400

@auth_bp.route('/login', methods=['POST'])
def login():
    """Enhanced user login with rate limiting and security measures"""
    try:
        # Get client IP for rate limiting
        client_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
        
        # Get and validate JSON data
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or not password:
            return jsonify({'error': 'Username and password are required'}), 400
        
        # Check rate limiting
        rate_limit_key = f"{client_ip}:{username}"
        if is_rate_limited(rate_limit_key):
            logger.warning(f"Rate limited login attempt from {client_ip} for {username}")
            return jsonify({
                'error': 'Too many failed login attempts. Please try again later.'
            }), 429
        
        # Authenticate user
        try:
            user = UserModel.authenticate_user(username, password)
            
            if not user:
                record_login_attempt(rate_limit_key, success=False)
                logger.warning(f"Failed login attempt for {username} from {client_ip}")
                return jsonify({'error': 'Invalid username or password'}), 401
            
            # Successful login
            record_login_attempt(rate_limit_key, success=True)
            
            # Update online status
            UserModel.update_online_status(user.id, True)
            
            # Create access token with additional claims
            access_token = create_access_token(
                identity=str(user.id),
                expires_delta=timedelta(days=1),
                additional_claims={
                    'username': user.username,
                    'login_time': datetime.utcnow().isoformat()
                }
            )
            
            logger.info(f"Successful login: {username} (ID: {user.id}) from {client_ip}")
            
            return jsonify({
                'message': 'Login successful',
                'access_token': access_token,
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'is_online': True
                }
            }), 200
            
        except Exception as e:
            record_login_attempt(rate_limit_key, success=False)
            logger.error(f"Login error for {username}: {e}")
            return jsonify({'error': 'Login failed. Please try again.'}), 500
        
    except Exception as e:
        logger.error(f"Login request error: {e}")
        return jsonify({'error': 'Invalid request format'}), 400

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Enhanced user logout with proper cleanup"""
    try:
        user_id = get_jwt_identity()
        jwt_claims = get_jwt()
        
        if not user_id:
            return jsonify({'error': 'Invalid token'}), 401
        
        # Update online status
        success = UserModel.update_online_status(int(user_id), False)
        
        if success:
            logger.info(f"User logged out successfully: {user_id}")
            return jsonify({
                'message': 'Logout successful',
                'logged_out_at': datetime.utcnow().isoformat()
            }), 200
        else:
            logger.warning(f"Logout failed - user not found: {user_id}")
            return jsonify({'error': 'User not found'}), 404
        
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return jsonify({'error': 'Logout failed'}), 500

@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get current user profile with enhanced data"""
    try:
        user_id = get_jwt_identity()
        jwt_claims = get_jwt()
        
        if not user_id:
            return jsonify({'error': 'Invalid token'}), 401
        
        user = UserModel.get_user_by_id(int(user_id))
        
        if not user:
            logger.warning(f"Profile request for non-existent user: {user_id}")
            return jsonify({'error': 'User not found'}), 404
        
        profile_data = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'is_online': user.is_online,
            'last_seen': user.last_seen.isoformat() if user.last_seen else None,
            'created_at': user.created_at.isoformat() if user.created_at else None,
            'login_time': jwt_claims.get('login_time')
        }
        
        logger.info(f"Profile retrieved for user: {user_id}")
        
        return jsonify({
            'user': profile_data
        }), 200
        
    except Exception as e:
        logger.error(f"Profile retrieval error: {e}")
        return jsonify({'error': 'Failed to retrieve profile'}), 500

@auth_bp.route('/validate-token', methods=['POST'])
@jwt_required()
def validate_token():
    """Validate JWT token and return user info"""
    try:
        user_id = get_jwt_identity()
        jwt_claims = get_jwt()
        
        if not user_id:
            return jsonify({'valid': False, 'error': 'Invalid token'}), 401
        
        user = UserModel.get_user_by_id(int(user_id))
        
        if not user:
            return jsonify({'valid': False, 'error': 'User not found'}), 404
        
        return jsonify({
            'valid': True,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_online': user.is_online
            },
            'token_info': {
                'expires': jwt_claims.get('exp'),
                'issued_at': jwt_claims.get('iat'),
                'login_time': jwt_claims.get('login_time')
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Token validation error: {e}")
        return jsonify({'valid': False, 'error': 'Token validation failed'}), 500

# Error handlers for auth blueprint
@auth_bp.errorhandler(400)
def auth_bad_request(error):
    return jsonify({'error': 'Bad request'}), 400

@auth_bp.errorhandler(401)
def auth_unauthorized(error):
    return jsonify({'error': 'Unauthorized'}), 401

@auth_bp.errorhandler(429)
def auth_rate_limit(error):
    return jsonify({'error': 'Too many requests'}), 429