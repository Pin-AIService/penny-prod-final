# PennyTeams - Microsoft Teams & Outlook Integration Bot

A comprehensive Microsoft Teams chatbot that seamlessly integrates with Outlook to provide scheduling, availability checking, meeting management, and natural conversation capabilities.

## 🚀 Features

### Core Capabilities
- **Natural Language Processing**: Understand scheduling requests in conversational language
- **Real-time Calendar Integration**: Check availability and create meetings via Microsoft Graph API
- **Email Automation**: Send professional meeting notifications and confirmations
- **Teams Integration**: Seamless interaction within Microsoft Teams channels and DMs
- **Smart Scheduling**: Suggest optimal meeting times based on attendee availability
- **Multi-user Support**: Handle requests from multiple team members simultaneously

### Advanced Features
- **Time Zone Handling**: Manage meetings across different time zones
- **Meeting Room Booking**: Reserve conference rooms and resources
- **Conflict Resolution**: Identify and suggest alternatives for scheduling conflicts
- **Bulk Operations**: Handle multiple meeting requests efficiently
- **Audit Logging**: Comprehensive logging for compliance and debugging

## 🛠️ Technology Stack

- **Bot Framework**: Microsoft Bot Framework SDK v4
- **Authentication**: Microsoft Graph API with OAuth 2.0
- **Database**: SQLite for local data storage
- **Runtime**: Node.js with TypeScript
- **Hosting**: Self-hosted solution with Docker support
- **Email**: Nodemailer for SMTP integration
- **Logging**: Winston for structured logging

## 📋 Prerequisites

- Node.js 18+ 
- Microsoft 365 account with Teams and Outlook
- Azure App Registration for bot and Graph API access
- SMTP server access (for email notifications)

## 🔧 Installation

### 1. Clone the Repository
```bash
git clone <repository-url>
cd PennyTeams
```

### 2. Install Dependencies
```bash
npm install
```

### 3. Environment Configuration
Copy the environment template and configure your settings:
```bash
cp env.example .env
```

Edit `.env` with your configuration:
```env
# Bot Framework Configuration
MICROSOFT_APP_ID=your_bot_app_id_here
MICROSOFT_APP_PASSWORD=your_bot_app_password_here
MICROSOFT_APP_TENANT_ID=your_tenant_id_here

# Microsoft Graph API Configuration
GRAPH_CLIENT_ID=your_graph_client_id_here
GRAPH_CLIENT_SECRET=your_graph_client_secret_here
GRAPH_TENANT_ID=your_tenant_id_here

# Email Configuration
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USER=your_email@yourdomain.com
SMTP_PASS=your_email_password
```

### 4. Build the Application
```bash
npm run build
```

### 5. Start the Bot
```bash
npm start
```

## 🐳 Docker Deployment

### Using Docker Compose (Recommended)
```bash
# Build and start services
docker-compose up -d

# View logs
docker-compose logs -f pennyteams-bot

# Stop services
docker-compose down
```

### Manual Docker Build
```bash
# Build image
docker build -t pennyteams-bot .

# Run container
docker run -d \
  --name pennyteams-bot \
  -p 3978:3978 \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  pennyteams-bot
```

## 🔐 Azure Setup

### 1. Create Bot Registration
1. Go to [Azure Portal](https://portal.azure.com)
2. Create a new "Bot Channels Registration"
3. Note the Bot ID and Bot Password

### 2. Create App Registration for Graph API
1. Go to [Azure Portal > App Registrations](https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps/ApplicationsListBlade)
2. Create a new registration
3. Add Graph API permissions:
   - `Calendars.ReadWrite`
   - `Mail.Send`
   - `User.Read`
   - `Team.ReadBasic.All`
4. Create a client secret
5. Note the Application ID and Client Secret

### 3. Configure Bot Framework
1. Go to [Bot Framework Portal](https://dev.botframework.com/)
2. Register your bot
3. Configure messaging endpoints
4. Add Teams channel

## 📱 Usage Examples

### Natural Language Commands
```
"Schedule a meeting with john@company.com tomorrow at 2 PM"
"Check if sarah and mike are available this afternoon"
"Reschedule the project meeting to Friday at 3 PM"
"Cancel the budget meeting"
"Book a 1-hour team review for next Monday"
```

### Quick Commands
```
/help - Show help and available commands
/status - Show your upcoming meetings
/preferences - Manage your settings
/schedule - Start scheduling a meeting
/availability - Check team availability
```

### Bot Responses
The bot will:
- Confirm meeting details before creating
- Send email notifications to all attendees
- Provide availability information
- Handle scheduling conflicts gracefully
- Send meeting reminders

## 🔍 API Endpoints

### Health Check
```
GET /health
```

### Bot Messages
```
POST /api/messages
```

### Teams Proactive Messages
```
POST /api/teams/messages
```

### Meeting Management
```
GET /api/meetings/:userId
POST /api/meetings
```

## 📊 Monitoring & Logging

### Log Files
- Application logs: `logs/pennyteams.log`
- Error logs: `logs/error.log`

### Health Monitoring
```bash
# Check bot health
curl http://localhost:3978/health

# View logs
tail -f logs/pennyteams.log
```

### Database
SQLite database located at `data/pennyteams.db`:
- User sessions and preferences
- Meeting data and audit logs
- Bot state management

## 🔧 Configuration

### Environment Variables
| Variable | Description | Default |
|----------|-------------|---------|
| `MICROSOFT_APP_ID` | Bot Framework App ID | Required |
| `MICROSOFT_APP_PASSWORD` | Bot Framework App Password | Required |
| `GRAPH_CLIENT_ID` | Graph API Client ID | Required |
| `GRAPH_CLIENT_SECRET` | Graph API Client Secret | Required |
| `SMTP_HOST` | SMTP server host | smtp.office365.com |
| `SMTP_PORT` | SMTP server port | 587 |
| `PORT` | Bot server port | 3978 |
| `NODE_ENV` | Environment | development |

### Feature Flags
```env
ENABLE_EMAIL_NOTIFICATIONS=true
ENABLE_CALENDAR_INTEGRATION=true
ENABLE_TEAMS_INTEGRATION=true
ENABLE_ANALYTICS=false
```

## 🧪 Testing

### Run Tests
```bash
npm test
```

### Development Mode
```bash
npm run dev
```

### Linting
```bash
npm run lint
```

## 🔒 Security Considerations

- **Data Privacy**: Minimal data storage, respect user privacy
- **Secure Authentication**: Proper token management and OAuth flows
- **Input Validation**: All user inputs are validated and sanitized
- **Rate Limiting**: Built-in rate limiting to prevent abuse
- **Audit Logging**: Comprehensive logging for security monitoring

## 🚨 Troubleshooting

### Common Issues

1. **Bot not responding**
   - Check bot registration and messaging endpoint
   - Verify environment variables
   - Check application logs

2. **Calendar access denied**
   - Verify Graph API permissions
   - Check client credentials
   - Ensure proper consent flow

3. **Email not sending**
   - Verify SMTP configuration
   - Check email credentials
   - Review firewall settings

4. **Database errors**
   - Ensure data directory is writable
   - Check SQLite permissions
   - Verify database path

### Debug Mode
```bash
# Enable debug logging
LOG_LEVEL=debug npm start
```

## 📈 Performance

- **Response Time**: Sub-second responses for simple queries
- **Concurrent Users**: Handles multiple simultaneous users
- **API Limits**: Respects Microsoft Graph API rate limits
- **Caching**: Intelligent caching for frequently accessed data

## 🔄 Updates & Maintenance

### Backup Strategy
```bash
# Backup database
cp data/pennyteams.db backup/pennyteams-$(date +%Y%m%d).db

# Backup logs
tar -czf backup/logs-$(date +%Y%m%d).tar.gz logs/
```

### Update Process
```bash
# Pull latest changes
git pull origin main

# Install dependencies
npm install

# Build application
npm run build

# Restart services
docker-compose restart
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

For support and questions:
- Check the troubleshooting section
- Review application logs
- Open an issue on GitHub
- Contact the development team

## 🗺️ Roadmap

- [ ] Advanced NLP with LUIS integration
- [ ] Meeting analytics and insights
- [ ] Integration with other calendar providers
- [ ] Mobile app companion
- [ ] Advanced reporting and dashboards
- [ ] Multi-language support
- [ ] Voice integration
- [ ] AI-powered meeting suggestions

---

**PennyTeams** - Making Teams scheduling effortless! 🚀 