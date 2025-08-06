import os
from datetime import timedelta
from pathlib import Path

class Config:
    """Enhanced configuration class with environment variable support"""
    
    # Base directory
    BASE_DIR = Path(__file__).parent.absolute()
    
    # Security settings
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-change-in-production'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.environ.get('JWT_EXPIRES_HOURS', 24))
    )
    JWT_ALGORITHM = 'HS256'
    
    # Database settings
    DATABASE_URL = os.environ.get('DATABASE_URL') or 'sqlite:///messaging.db'
    DATABASE_POOL_SIZE = int(os.environ.get('DATABASE_POOL_SIZE', 10))
    DATABASE_POOL_RECYCLE = int(os.environ.get('DATABASE_POOL_RECYCLE', 3600))
    
    # File upload settings
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or 'uploads'
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_FILE_SIZE', 100)) * 1024 * 1024  # Default 100MB
    
    # Server settings
    HOST = os.environ.get('HOST', '0.0.0.0')
    PORT = int(os.environ.get('PORT', 5000))
    DEBUG = os.environ.get('FLASK_ENV') == 'development'
    
    # CORS settings
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '*').split(',')
    
    # WebSocket settings
    SOCKETIO_ASYNC_MODE = os.environ.get('SOCKETIO_ASYNC_MODE', 'threading')
    SOCKETIO_PING_TIMEOUT = int(os.environ.get('SOCKETIO_PING_TIMEOUT', 60))
    SOCKETIO_PING_INTERVAL = int(os.environ.get('SOCKETIO_PING_INTERVAL', 25))
    
    # Rate limiting settings
    RATE_LIMIT_ENABLED = os.environ.get('RATE_LIMIT_ENABLED', 'true').lower() == 'true'
    MAX_LOGIN_ATTEMPTS = int(os.environ.get('MAX_LOGIN_ATTEMPTS', 5))
    LOCKOUT_DURATION_MINUTES = int(os.environ.get('LOCKOUT_DURATION_MINUTES', 15))
    
    # Logging settings
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    LOG_FILE = os.environ.get('LOG_FILE', 'app.log')
    LOG_MAX_BYTES = int(os.environ.get('LOG_MAX_BYTES', 10485760))  # 10MB
    LOG_BACKUP_COUNT = int(os.environ.get('LOG_BACKUP_COUNT', 5))
    
    # File type restrictions
    ALLOWED_EXTENSIONS = {
        'image': {
            'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'tiff', 'svg'
        },
        'video': {
            'mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv', '3gp'
        },
        'audio': {
            'mp3', 'wav', 'ogg', 'aac', 'm4a', 'flac', 'wma'
        },
        'document': {
            'pdf', 'doc', 'docx', 'txt', 'rtf', 'xls', 'xlsx', 
            'ppt', 'pptx', 'csv', 'odt', 'ods', 'odp'
        },
        'archive': {
            'zip', 'rar', '7z', 'tar', 'gz', 'bz2'
        },
        'code': {
            'py', 'js', 'html', 'css', 'json', 'xml', 'sql', 
            'php', 'java', 'cpp', 'c', 'h', 'cs', 'go', 'rs'
        }
    }
    
    # Security headers
    SECURITY_HEADERS = {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'X-XSS-Protection': '1; mode=block',
        'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
        'Referrer-Policy': 'strict-origin-when-cross-origin'
    }
    
    # WebRTC settings
    WEBRTC_STUN_SERVERS = [
        'stun:stun.l.google.com:19302',
        'stun:stun1.l.google.com:19302',
        'stun:stun2.l.google.com:19302',
        'stun:stun3.l.google.com:19302'
    ]
    
    # Custom TURN servers (if available)
    WEBRTC_TURN_SERVERS = []
    turn_server = os.environ.get('TURN_SERVER')
    if turn_server:
        WEBRTC_TURN_SERVERS.append({
            'urls': turn_server,
            'username': os.environ.get('TURN_USERNAME', ''),
            'credential': os.environ.get('TURN_PASSWORD', '')
        })
    
    # Message settings
    MAX_MESSAGE_LENGTH = int(os.environ.get('MAX_MESSAGE_LENGTH', 2000))
    MESSAGE_HISTORY_LIMIT = int(os.environ.get('MESSAGE_HISTORY_LIMIT', 50))
    
    # Call settings
    MAX_CALL_DURATION_MINUTES = int(os.environ.get('MAX_CALL_DURATION_MINUTES', 60))
    CALL_TIMEOUT_SECONDS = int(os.environ.get('CALL_TIMEOUT_SECONDS', 30))
    
    @classmethod
    def validate_config(cls):
        """Validate configuration settings"""
        errors = []
        
        # Check required directories
        upload_dir = Path(cls.UPLOAD_FOLDER)
        if not upload_dir.exists():
            try:
                upload_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                errors.append(f"Cannot create upload directory: {e}")
        
        # Validate file size limits
        if cls.MAX_CONTENT_LENGTH <= 0:
            errors.append("MAX_CONTENT_LENGTH must be positive")
        
        if cls.MAX_CONTENT_LENGTH > 1024 * 1024 * 1024:  # 1GB limit
            errors.append("MAX_CONTENT_LENGTH should not exceed 1GB")
        
        # Validate JWT settings
        if len(cls.SECRET_KEY) < 32:
            errors.append("SECRET_KEY should be at least 32 characters long")
        
        if len(cls.JWT_SECRET_KEY) < 32:
            errors.append("JWT_SECRET_KEY should be at least 32 characters long")
        
        # Validate database settings
        if not cls.DATABASE_URL:
            errors.append("DATABASE_URL is required")
        
        # Validate rate limiting
        if cls.MAX_LOGIN_ATTEMPTS <= 0:
            errors.append("MAX_LOGIN_ATTEMPTS must be positive")
        
        if cls.LOCKOUT_DURATION_MINUTES <= 0:
            errors.append("LOCKOUT_DURATION_MINUTES must be positive")
        
        return errors
    
    @classmethod
    def get_allowed_extensions_flat(cls):
        """Get all allowed extensions as a flat set"""
        extensions = set()
        for file_type_extensions in cls.ALLOWED_EXTENSIONS.values():
            extensions.update(file_type_extensions)
        return extensions
    
    @classmethod
    def is_extension_allowed(cls, extension, file_type=None):
        """Check if an extension is allowed for a specific file type or any type"""
        extension = extension.lower().lstrip('.')
        
        if file_type:
            return extension in cls.ALLOWED_EXTENSIONS.get(file_type, set())
        
        return extension in cls.get_allowed_extensions_flat()
    
    @classmethod
    def get_file_type_for_extension(cls, extension):
        """Get the file type for a given extension"""
        extension = extension.lower().lstrip('.')
        
        for file_type, extensions in cls.ALLOWED_EXTENSIONS.items():
            if extension in extensions:
                return file_type
        
        return 'document'  # Default fallback

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    LOG_LEVEL = 'DEBUG'
    
    # Less strict security for development
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)
    MAX_LOGIN_ATTEMPTS = 10
    LOCKOUT_DURATION_MINUTES = 5

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    LOG_LEVEL = 'INFO'
    
    # Stricter security for production
    MAX_LOGIN_ATTEMPTS = 3
    LOCKOUT_DURATION_MINUTES = 30
    
    @classmethod
    def validate_production_config(cls):
        """Additional validation for production"""
        errors = cls.validate_config()
        
        # Production-specific validations
        if cls.SECRET_KEY == 'dev-secret-key-change-in-production':
            errors.append("SECRET_KEY must be changed in production")
        
        if cls.JWT_SECRET_KEY == 'jwt-secret-key-change-in-production':
            errors.append("JWT_SECRET_KEY must be changed in production")
        
        if '*' in cls.CORS_ORIGINS:
            errors.append("CORS_ORIGINS should not include '*' in production")
        
        return errors

class TestingConfig(Config):
    """Testing configuration"""
    TESTING = True
    DEBUG = True
    DATABASE_URL = 'sqlite:///:memory:'
    LOG_LEVEL = 'WARNING'
    
    # Disable rate limiting for tests
    RATE_LIMIT_ENABLED = False
    MAX_LOGIN_ATTEMPTS = 1000

# Configuration mapping
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}

def get_config(config_name=None):
    """Get configuration class based on environment"""
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'default')
    
    return config.get(config_name, config['default'])