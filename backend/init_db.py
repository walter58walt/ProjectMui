#!/usr/bin/env python3
"""
Database initialization script
Run this to set up the database schema properly
"""

import sys
import os
import logging

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import init_db, reset_database, get_database_stats
from models import UserModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def initialize_database():
    """Initialize the database with proper schema"""
    try:
        logger.info("Initializing database...")
        
        # Initialize database
        init_db()
        
        # Get stats
        stats = get_database_stats()
        logger.info(f"Database initialized successfully. Stats: {stats}")
        
        logger.info("Database setup complete!")
        return True
        
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return False

def reset_and_initialize():
    """Reset and reinitialize the database"""
    try:
        logger.warning("Resetting database - all data will be lost!")
        
        # Reset database
        reset_database()
        
        # Get stats
        stats = get_database_stats()
        logger.info(f"Database reset and initialized. Stats: {stats}")
        
        logger.info("Database reset complete!")
        return True
        
    except Exception as e:
        logger.error(f"Failed to reset database: {e}")
        return False

def create_test_user():
    """Create a test user for testing"""
    try:
        logger.info("Creating test user...")
        
        user_id = UserModel.create_user(
            username="testuser",
            email="test@example.com",
            password="TestPass123"
        )
        
        logger.info(f"Test user created with ID: {user_id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create test user: {e}")
        return False

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Database initialization script")
    parser.add_argument("--reset", action="store_true", help="Reset the database")
    parser.add_argument("--test-user", action="store_true", help="Create a test user")
    
    args = parser.parse_args()
    
    if args.reset:
        success = reset_and_initialize()
    else:
        success = initialize_database()
    
    if success and args.test_user:
        create_test_user()
    
    if success:
        logger.info("Database setup completed successfully!")
        sys.exit(0)
    else:
        logger.error("Database setup failed!")
        sys.exit(1)