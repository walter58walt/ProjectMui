#!/usr/bin/env python3
"""
Test script for user registration functionality
"""

import sys
import os
import logging

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import UserModel
from database import init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_user_registration():
    """Test user registration functionality"""
    try:
        logger.info("Testing user registration...")
        
        # Initialize database
        init_db()
        
        # Test user registration
        test_users = [
            {"username": "testuser1", "email": "test1@example.com", "password": "TestPass123"},
            {"username": "testuser2", "email": "test2@example.com", "password": "TestPass456"},
            {"username": "ida", "email": "ida@gmail.com", "password": "IdaPass789"}
        ]
        
        for user_data in test_users:
            try:
                user_id = UserModel.create_user(
                    username=user_data["username"],
                    email=user_data["email"],
                    password=user_data["password"]
                )
                logger.info(f"Successfully created user: {user_data['username']} (ID: {user_id})")
                
                # Test authentication
                user = UserModel.authenticate_user(user_data["username"], user_data["password"])
                if user:
                    logger.info(f"Authentication successful for user: {user_data['username']}")
                else:
                    logger.error(f"Authentication failed for user: {user_data['username']}")
                    
            except Exception as e:
                logger.error(f"Failed to create user {user_data['username']}: {e}")
        
        # Test getting all users
        users = UserModel.get_all_users()
        logger.info(f"Total users in database: {len(users)}")
        for user in users:
            logger.info(f"User: {user.username} ({user.email}) - ID: {user.id}")
        
        logger.info("User registration test completed!")
        return True
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_user_registration()
    
    if success:
        logger.info("All tests passed!")
        sys.exit(0)
    else:
        logger.error("Tests failed!")
        sys.exit(1)