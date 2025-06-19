# 🚫 NO MICROSOFT - PennyTeams Simple Setup

**FUCK MICROSOFT!** This setup uses ZERO Microsoft services, NO credit cards, NO Azure, NO registration.

## 🎯 What We'll Build Instead

A **local scheduling assistant** that:
- ✅ Runs completely on your computer
- ✅ Uses free email services (Gmail, etc.)
- ✅ Stores data locally (SQLite)
- ✅ Works with any calendar (Google Calendar, etc.)
- ✅ NO Microsoft dependencies
- ✅ NO credit cards
- ✅ NO registrations

## 🚀 Quick Setup (5 minutes)

### Step 1: Install Dependencies
```bash
npm install
```

### Step 2: Simple Configuration
```bash
# Run the simple setup
node scripts/simple-setup.js
```

### Step 3: Use Free Email Service
Choose one:
- **Gmail** (free)
- **ProtonMail** (free)
- **Tutanota** (free)
- **Your existing email provider**

### Step 4: Run Locally
```bash
npm run build
npm start
```

## 📧 Email Configuration (Free Options)

### Option A: Gmail (Free)
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
```

### Option B: ProtonMail (Free)
```env
SMTP_HOST=127.0.0.1
SMTP_PORT=1025
SMTP_USER=your-email@protonmail.com
SMTP_PASS=your-password
```

### Option C: Local SMTP (Free)
```env
SMTP_HOST=localhost
SMTP_PORT=1025
SMTP_USER=local
SMTP_PASS=local
```

## 📅 Calendar Integration (Free)

### Google Calendar (Free)
- Use Google Calendar API (free tier)
- No credit card required
- Works with any Google account

### Local Calendar Files
- Store meetings as local files
- No external dependencies
- Complete privacy

## 🎉 What You Get

✅ **Local Scheduling Bot**
- Create meetings
- Send email notifications
- Store data locally
- No external dependencies

✅ **Free Email Integration**
- Use any free email service
- No Microsoft required
- Professional notifications

✅ **Local Data Storage**
- SQLite database
- Your data stays on your computer
- No cloud storage needed

✅ **Web Interface**
- Access via browser
- Simple and clean
- No Teams required

## 🔧 Simple Commands

```bash
# Start the bot
npm start

# Access web interface
open http://localhost:3978

# Send a test email
curl -X POST http://localhost:3978/api/test-email
```

## 📱 Usage Examples

### Web Interface
- Open `http://localhost:3978` in your browser
- Create meetings through the web form
- View your schedule
- Send notifications

### API Endpoints
```bash
# Create a meeting
curl -X POST http://localhost:3978/api/meetings \
  -H "Content-Type: application/json" \
  -d '{
    "subject": "Team Meeting",
    "startTime": "2024-01-15T10:00:00Z",
    "attendees": ["john@example.com", "sarah@example.com"]
  }'

# Get meetings
curl http://localhost:3978/api/meetings

# Send notification
curl -X POST http://localhost:3978/api/notify \
  -H "Content-Type: application/json" \
  -d '{
    "to": "team@example.com",
    "subject": "Meeting Reminder",
    "message": "Don\'t forget the meeting!"
  }'
```

## 🚫 What We DON'T Use

❌ **Microsoft Teams** - Use web interface instead
❌ **Azure** - Run locally
❌ **Microsoft Graph** - Use local calendar files
❌ **Bot Framework** - Use web API instead
❌ **Credit Cards** - Everything is free
❌ **Registrations** - No accounts needed

## 🎯 Alternative Features

Instead of Teams integration, you get:
- **Web Dashboard** for managing meetings
- **Email Notifications** via free email services
- **Local Calendar Files** for scheduling
- **REST API** for integrations
- **Command Line Interface** for power users

## 🚀 Ready to Start?

1. **No Microsoft account needed**
2. **No credit card required**
3. **No registrations**
4. **Everything runs locally**
5. **Use free email services**

Just run:
```bash
npm install
node scripts/simple-setup.js
npm start
```

**That's it!** Your local scheduling assistant is ready! 🎉 