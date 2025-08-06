import React, { useState, useEffect, useCallback } from 'react';
import AuthForm from './components/AuthForm';
import ChatApp from './components/ChatApp';
import LoadingSpinner from './components/LoadingSpinner';
import ErrorBoundary from './components/ErrorBoundary';
import './App.css';

const App = () => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [currentUser, setCurrentUser] = useState(null);
  const [token, setToken] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isOnline, setIsOnline] = useState(navigator.onLine);

  // Check authentication status on app load
  useEffect(() => {
    checkAuthStatus();
    
    // Listen for online/offline events
    const handleOnline = () => setIsOnline(true);
    const handleOffline = () => setIsOnline(false);
    
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  const checkAuthStatus = async () => {
    try {
      setIsLoading(true);
      setError(null);
      
      const savedToken = localStorage.getItem('token');
      const savedUser = localStorage.getItem('user');
      
      if (savedToken && savedUser) {
        // Validate token with server
        const isValid = await validateToken(savedToken);
        
        if (isValid) {
          setToken(savedToken);
          setCurrentUser(JSON.parse(savedUser));
          setIsAuthenticated(true);
        } else {
          // Token is invalid, clear storage
          clearAuthData();
        }
      }
    } catch (error) {
      console.error('Auth check error:', error);
      setError('Failed to check authentication status');
      clearAuthData();
    } finally {
      setIsLoading(false);
    }
  };

  const validateToken = async (token) => {
    try {
      const response = await fetch(`${process.env.REACT_APP_API_URL || 'http://localhost:5000'}/api/auth/validate-token`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });
      
      if (response.ok) {
        const data = await response.json();
        return data.valid;
      }
      
      return false;
    } catch (error) {
      console.error('Token validation error:', error);
      return false;
    }
  };

  const clearAuthData = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setToken(null);
    setCurrentUser(null);
    setIsAuthenticated(false);
  };

  const handleAuthSuccess = useCallback((newToken, user) => {
    try {
      setToken(newToken);
      setCurrentUser(user);
      setIsAuthenticated(true);
      setError(null);
      
      // Store in localStorage
      localStorage.setItem('token', newToken);
      localStorage.setItem('user', JSON.stringify(user));
      
      console.log('Authentication successful:', user.username);
    } catch (error) {
      console.error('Auth success handler error:', error);
      setError('Failed to complete authentication');
    }
  }, []);

  const handleLogout = useCallback(async () => {
    try {
      setIsLoading(true);
      
      // Notify server about logout
      if (token) {
        try {
          await fetch(`${process.env.REACT_APP_API_URL || 'http://localhost:5000'}/api/auth/logout`, {
            method: 'POST',
            headers: {
              'Authorization': `Bearer ${token}`,
              'Content-Type': 'application/json'
            }
          });
        } catch (error) {
          console.warn('Logout request failed:', error);
          // Continue with local logout even if server request fails
        }
      }
      
      // Clear local state and storage
      clearAuthData();
      
      console.log('Logout successful');
    } catch (error) {
      console.error('Logout error:', error);
      setError('Logout failed');
      // Still clear auth data on error
      clearAuthData();
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  const handleError = useCallback((error) => {
    console.error('App error:', error);
    setError(error.message || 'An unexpected error occurred');
  }, []);

  const dismissError = () => {
    setError(null);
  };

  // Show loading spinner during initial load
  if (isLoading && !isAuthenticated) {
    return (
      <div className="app-loading">
        <LoadingSpinner />
        <p>Loading...</p>
      </div>
    );
  }

  return (
    <ErrorBoundary onError={handleError}>
      <div className="app">
        {/* Offline indicator */}
        {!isOnline && (
          <div className="offline-banner">
            <span>⚠️ You are offline. Some features may not work.</span>
          </div>
        )}
        
        {/* Error display */}
        {error && (
          <div className="error-banner">
            <span>{error}</span>
            <button onClick={dismissError} className="error-dismiss">
              ✕
            </button>
          </div>
        )}
        
        {/* Main content */}
        {!isAuthenticated ? (
          <AuthForm 
            onAuthSuccess={handleAuthSuccess}
            onError={handleError}
            isLoading={isLoading}
          />
        ) : (
          <ChatApp 
            currentUser={currentUser}
            token={token}
            onLogout={handleLogout}
            onError={handleError}
            isOnline={isOnline}
          />
        )}
        
        {/* Loading overlay for operations */}
        {isLoading && isAuthenticated && (
          <div className="loading-overlay">
            <LoadingSpinner />
          </div>
        )}
      </div>
    </ErrorBoundary>
  );
};

export default App;