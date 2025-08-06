# Real-Time Chat Application

A modern, full-featured chat application built with Flask (backend) and React (frontend), featuring real-time messaging, file sharing, voice/video calls, and more.

## 🚀 Features

### Core Features
- **Real-time messaging** with WebSocket support
- **User authentication** with JWT tokens
- **File sharing** (images, videos, audio, documents)
- **Voice and video calls** with WebRTC
- **Online/offline status** tracking
- **Typing indicators**
- **Message delivery and read receipts**
- **Audio recording** and playback

### Enhanced Features
- **Responsive design** for mobile and desktop
- **Dark mode support**
- **Password strength validation**
- **Rate limiting** for security
- **Error boundary** handling
- **Offline mode detection**
- **Message history** and pagination
- **File download** with proper authorization

## 🏗️ Architecture

### Backend (Flask)
- **Flask-SocketIO** for real-time communication
- **SQLAlchemy** for database management
- **JWT** for authentication
- **Werkzeug** for password hashing
- **Flask-CORS** for cross-origin requests

### Frontend (React)
- **Socket.IO Client** for real-time communication
- **Modern React Hooks** for state management
- **CSS Variables** for theming
- **WebRTC** for peer-to-peer calls
- **Responsive design** with mobile support

### Database Schema
- **Users**: Authentication and profile data
- **Messages**: Chat messages with file attachments
- **Call Sessions**: Voice/video call history
- **User Sessions**: Login session tracking

## 📋 Prerequisites

- Python 3.8+
- Node.js 16+
- npm or yarn
- Modern web browser with WebRTC support

## 🛠️ Installation

### Backend Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd chat-application
   ```

2. **Set up Python virtual environment**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set environment variables** (optional)
   ```bash
   export SECRET_KEY="your-secret-key-here"
   export JWT_SECRET_KEY="your-jwt-secret-key"
   export DATABASE_URL="sqlite:///messaging.db"  # or PostgreSQL/MySQL URL
   export FLASK_ENV="development"
   ```

5. **Initialize the database**
   ```bash
   python -c "from app import app; from database import init_db; init_db()"
   ```

6. **Run the backend server**
   ```bash
   python app.py
   ```

   The backend will be available at `http://localhost:5000`

### Frontend Setup

1. **Navigate to frontend directory**
   ```bash
   cd ../react-frontend
   ```

2. **Install Node.js dependencies**
   ```bash
   npm install
   # or
   yarn install
   ```

3. **Set environment variables** (create `.env` file)
   ```env
   REACT_APP_API_URL=http://localhost:5000
   ```

4. **Start the development server**
   ```bash
   npm start
   # or
   yarn start
   ```

   The frontend will be available at `http://localhost:3000`

## 🔧 Configuration

### Backend Configuration

The backend can be configured using environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask secret key | `dev-secret-key-change-in-production` |
| `JWT_SECRET_KEY` | JWT signing key | `jwt-secret-key-change-in-production` |
| `DATABASE_URL` | Database connection URL | `sqlite:///messaging.db` |
| `FLASK_ENV` | Flask environment | `development` |
| `HOST` | Server host | `0.0.0.0` |
| `PORT` | Server port | `5000` |
| `MAX_FILE_SIZE` | Max upload size (MB) | `100` |
| `CORS_ORIGINS` | Allowed CORS origins | `*` |

### Frontend Configuration

Create a `.env` file in the `react-frontend` directory:

```env
REACT_APP_API_URL=http://localhost:5000
```

## 🚀 Deployment

### Backend Deployment

1. **Production configuration**
   ```bash
   export FLASK_ENV=production
   export SECRET_KEY="your-secure-secret-key"
   export JWT_SECRET_KEY="your-secure-jwt-key"
   export DATABASE_URL="postgresql://user:pass@localhost/chatdb"
   ```

2. **Using Gunicorn**
   ```bash
   pip install gunicorn
   gunicorn --worker-class eventlet -w 1 app:app
   ```

3. **Using Docker** (optional)
   ```dockerfile
   FROM python:3.9-slim
   WORKDIR /app
   COPY requirements.txt .
   RUN pip install -r requirements.txt
   COPY . .
   EXPOSE 5000
   CMD ["gunicorn", "--worker-class", "eventlet", "-w", "1", "--bind", "0.0.0.0:5000", "app:app"]
   ```

### Frontend Deployment

1. **Build for production**
   ```bash
   npm run build
   ```

2. **Serve with a web server**
   ```bash
   npm install -g serve
   serve -s build -l 3000
   ```

## 📱 Usage

### Getting Started

1. **Register a new account**
   - Open the application
   - Click "Create Account"
   - Fill in username, email, and password
   - Password must meet security requirements

2. **Login**
   - Enter username/email and password
   - Click "Sign In"

3. **Start chatting**
   - Select a user from the sidebar
   - Type your message and press Enter
   - Share files using the attachment button
   - Make voice/video calls using the call buttons

### Features Guide

#### Messaging
- Type messages in the input field
- Press Enter to send
- Use Shift+Enter for new lines
- Files are automatically categorized by type

#### File Sharing
- Click the attachment button (📎)
- Select one or more files
- Supported types: images, videos, audio, documents
- Files are automatically uploaded and shared

#### Voice/Video Calls
- Click the phone (🎵) or video (📹) button
- Wait for the other user to answer
- Use controls to mute/unmute or turn video on/off
- Click "Hang Up" to end the call

#### Audio Recording
- Click the record button (bottom-left)
- Start speaking
- Click "Stop" to send or "Cancel" to discard

## 🔒 Security Features

- **Password hashing** with Werkzeug
- **JWT token authentication**
- **Rate limiting** on login attempts
- **File type validation**
- **SQL injection protection**
- **CORS configuration**
- **Input sanitization**

## 🐛 Troubleshooting

### Common Issues

1. **WebSocket connection fails**
   - Check if the backend is running
   - Verify CORS configuration
   - Check browser console for errors

2. **File upload fails**
   - Check file size limits
   - Verify file type is supported
   - Ensure upload directory exists

3. **Video calls don't work**
   - Allow camera/microphone permissions
   - Check WebRTC browser support
   - Verify network connectivity

### Debug Mode

Enable debug mode for detailed logging:

```bash
export FLASK_ENV=development
export LOG_LEVEL=DEBUG
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Flask and React communities
- Socket.IO for real-time communication
- WebRTC for peer-to-peer calls
- SQLAlchemy for database management

## 📞 Support

For support, please open an issue on GitHub or contact the development team.

---

**Note**: This is a demonstration application. For production use, ensure proper security measures, monitoring, and scalability considerations are implemented.
