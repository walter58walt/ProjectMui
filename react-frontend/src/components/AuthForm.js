import React, { useState, useCallback } from 'react';
import LoadingSpinner from './LoadingSpinner';

const AuthForm = ({ onAuthSuccess, onError, isLoading: parentLoading }) => {
  const [isLoginMode, setIsLoginMode] = useState(true);
  const [authForm, setAuthForm] = useState({ 
    username: '', 
    email: '', 
    password: '',
    confirmPassword: ''
  });
  const [authError, setAuthError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [showPassword, setShowPassword] = useState(false);
  const [passwordStrength, setPasswordStrength] = useState(0);

  const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:5000';

  // Password strength calculation
  const calculatePasswordStrength = (password) => {
    let strength = 0;
    if (password.length >= 8) strength += 1;
    if (/[a-z]/.test(password)) strength += 1;
    if (/[A-Z]/.test(password)) strength += 1;
    if (/[0-9]/.test(password)) strength += 1;
    if (/[^A-Za-z0-9]/.test(password)) strength += 1;
    return strength;
  };

  const getPasswordStrengthText = (strength) => {
    const levels = ['Very Weak', 'Weak', 'Fair', 'Good', 'Strong'];
    return levels[strength] || 'Very Weak';
  };

  const getPasswordStrengthColor = (strength) => {
    const colors = ['#ff4444', '#ff8800', '#ffbb00', '#88cc00', '#00cc44'];
    return colors[strength] || colors[0];
  };

  // Form validation
  const validateForm = () => {
    const errors = {};

    // Username validation
    if (!authForm.username.trim()) {
      errors.username = 'Username is required';
    } else if (authForm.username.length < 3) {
      errors.username = 'Username must be at least 3 characters';
    } else if (authForm.username.length > 50) {
      errors.username = 'Username must be less than 50 characters';
    } else if (!/^[a-zA-Z0-9_-]+$/.test(authForm.username)) {
      errors.username = 'Username can only contain letters, numbers, underscores, and hyphens';
    }

    // Email validation (only for registration)
    if (!isLoginMode) {
      if (!authForm.email.trim()) {
        errors.email = 'Email is required';
      } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(authForm.email)) {
        errors.email = 'Please enter a valid email address';
      }
    }

    // Password validation
    if (!authForm.password) {
      errors.password = 'Password is required';
    } else if (!isLoginMode) {
      if (authForm.password.length < 8) {
        errors.password = 'Password must be at least 8 characters long';
      } else if (!/(?=.*[a-z])/.test(authForm.password)) {
        errors.password = 'Password must contain at least one lowercase letter';
      } else if (!/(?=.*[A-Z])/.test(authForm.password)) {
        errors.password = 'Password must contain at least one uppercase letter';
      } else if (!/(?=.*\d)/.test(authForm.password)) {
        errors.password = 'Password must contain at least one number';
      }

      // Confirm password validation
      if (authForm.password !== authForm.confirmPassword) {
        errors.confirmPassword = 'Passwords do not match';
      }
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleInputChange = useCallback((e) => {
    const { name, value } = e.target;
    
    setAuthForm(prev => ({ ...prev, [name]: value }));
    
    // Clear field error when user starts typing
    if (fieldErrors[name]) {
      setFieldErrors(prev => ({ ...prev, [name]: '' }));
    }
    
    // Update password strength for registration
    if (name === 'password' && !isLoginMode) {
      setPasswordStrength(calculatePasswordStrength(value));
    }
    
    // Clear general auth error
    if (authError) {
      setAuthError('');
    }
  }, [fieldErrors, authError, isLoginMode]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!validateForm()) {
      return;
    }
    
    setIsLoading(true);
    setAuthError('');
    
    const url = `${API_URL}/api/auth/${isLoginMode ? 'login' : 'register'}`;
    const payload = isLoginMode 
      ? { username: authForm.username.trim(), password: authForm.password }
      : { 
          username: authForm.username.trim(), 
          email: authForm.email.trim().toLowerCase(), 
          password: authForm.password 
        };
    
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        body: JSON.stringify(payload),
      });
      
      const data = await response.json();
      
      if (response.ok) {
        const user = isLoginMode 
          ? data.user 
          : { 
              id: data.user?.id || data.user_id, 
              username: authForm.username.trim(), 
              email: authForm.email.trim().toLowerCase() 
            };
        
        onAuthSuccess(data.access_token, user);
      } else {
        setAuthError(data.error || `${isLoginMode ? 'Login' : 'Registration'} failed`);
      }
    } catch (error) {
      console.error('Auth error:', error);
      setAuthError('Network error. Please check your connection and try again.');
      
      if (onError) {
        onError(error);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const toggleMode = () => {
    setIsLoginMode(!isLoginMode);
    setAuthError('');
    setFieldErrors({});
    setAuthForm({ 
      username: '', 
      email: '', 
      password: '',
      confirmPassword: ''
    });
    setPasswordStrength(0);
  };

  const isFormDisabled = isLoading || parentLoading;

  return (
    <div className="auth-container">
      <div className="auth-form">
        <div className="auth-header">
          <h2>{isLoginMode ? 'Welcome Back' : 'Create Account'}</h2>
          <p>{isLoginMode ? 'Sign in to continue' : 'Join our chat community'}</p>
        </div>
        
        <form onSubmit={handleSubmit} noValidate>
          {/* Username field */}
          <div className="form-group">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              type="text"
              name="username"
              value={authForm.username}
              onChange={handleInputChange}
              placeholder="Enter your username"
              disabled={isFormDisabled}
              className={fieldErrors.username ? 'error' : ''}
              autoComplete="username"
              required
            />
            {fieldErrors.username && (
              <span className="field-error">{fieldErrors.username}</span>
            )}
          </div>

          {/* Email field (registration only) */}
          {!isLoginMode && (
            <div className="form-group">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
                name="email"
                value={authForm.email}
                onChange={handleInputChange}
                placeholder="Enter your email"
                disabled={isFormDisabled}
                className={fieldErrors.email ? 'error' : ''}
                autoComplete="email"
                required
              />
              {fieldErrors.email && (
                <span className="field-error">{fieldErrors.email}</span>
              )}
            </div>
          )}

          {/* Password field */}
          <div className="form-group">
            <label htmlFor="password">Password</label>
            <div className="password-input-container">
              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                name="password"
                value={authForm.password}
                onChange={handleInputChange}
                placeholder="Enter your password"
                disabled={isFormDisabled}
                className={fieldErrors.password ? 'error' : ''}
                autoComplete={isLoginMode ? 'current-password' : 'new-password'}
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword(!showPassword)}
                disabled={isFormDisabled}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? '👁️' : '👁️‍🗨️'}
              </button>
            </div>
            {fieldErrors.password && (
              <span className="field-error">{fieldErrors.password}</span>
            )}
            
            {/* Password strength indicator (registration only) */}
            {!isLoginMode && authForm.password && (
              <div className="password-strength">
                <div className="strength-bar">
                  <div 
                    className="strength-fill"
                    style={{
                      width: `${(passwordStrength / 5) * 100}%`,
                      backgroundColor: getPasswordStrengthColor(passwordStrength)
                    }}
                  />
                </div>
                <span 
                  className="strength-text"
                  style={{ color: getPasswordStrengthColor(passwordStrength) }}
                >
                  {getPasswordStrengthText(passwordStrength)}
                </span>
              </div>
            )}
          </div>

          {/* Confirm password field (registration only) */}
          {!isLoginMode && (
            <div className="form-group">
              <label htmlFor="confirmPassword">Confirm Password</label>
              <input
                id="confirmPassword"
                type={showPassword ? 'text' : 'password'}
                name="confirmPassword"
                value={authForm.confirmPassword}
                onChange={handleInputChange}
                placeholder="Confirm your password"
                disabled={isFormDisabled}
                className={fieldErrors.confirmPassword ? 'error' : ''}
                autoComplete="new-password"
                required
              />
              {fieldErrors.confirmPassword && (
                <span className="field-error">{fieldErrors.confirmPassword}</span>
              )}
            </div>
          )}

          {/* Submit button */}
          <button 
            type="submit" 
            className="auth-btn"
            disabled={isFormDisabled}
          >
            {isLoading ? (
              <LoadingSpinner size="small" color="white" />
            ) : (
              isLoginMode ? 'Sign In' : 'Create Account'
            )}
          </button>
        </form>

        {/* Mode toggle */}
        <div className="auth-switch">
          <p>
            {isLoginMode ? "Don't have an account?" : 'Already have an account?'}
            <button 
              onClick={toggleMode} 
              className="link-btn"
              disabled={isFormDisabled}
            >
              {isLoginMode ? 'Create Account' : 'Sign In'}
            </button>
          </p>
        </div>

        {/* Error display */}
        {authError && (
          <div className="error-message" role="alert">
            <span>⚠️ {authError}</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default AuthForm;