import express from 'express';
import { config } from './config';
import { logInfo, logError } from './utils/logger';
import { databaseService } from './models/database';
import { emailService } from './services/emailService';
import helmet from 'helmet';
import cors from 'cors';
import compression from 'compression';
import path from 'path';
import fs from 'fs';

// Create Express app
const app = express();

// Security middleware
app.use(helmet());
app.use(cors());
app.use(compression());

// Parse JSON bodies
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

// Serve static files
app.use(express.static(path.join(__dirname, '../public')));

// Health check endpoint
app.get('/health', (req, res) => {
  res.status(200).json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    version: '1.0.0',
    botName: config.bot.name,
    mode: 'local',
  });
});

// Web interface
app.get('/', (req, res) => {
  res.send(`
    <!DOCTYPE html>
    <html>
    <head>
      <title>${config.bot.displayName}</title>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        h1 { color: #333; text-align: center; margin-bottom: 30px; }
        .form-group { margin-bottom: 20px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; color: #555; }
        input, textarea, select { width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; font-size: 16px; }
        button { background: #0078d4; color: white; padding: 12px 24px; border: none; border-radius: 5px; cursor: pointer; font-size: 16px; }
        button:hover { background: #106ebe; }
        .meeting-list { margin-top: 30px; }
        .meeting-item { background: #f9f9f9; padding: 15px; margin-bottom: 10px; border-radius: 5px; border-left: 4px solid #0078d4; }
        .status { padding: 10px; margin: 10px 0; border-radius: 5px; }
        .success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
      </style>
    </head>
    <body>
      <div class="container">
        <h1>🤖 ${config.bot.displayName}</h1>
        <p style="text-align: center; color: #666;">Local Scheduling Assistant (No Microsoft Required!)</p>
        
        <form id="meetingForm">
          <div class="form-group">
            <label for="subject">Meeting Subject:</label>
            <input type="text" id="subject" name="subject" required>
          </div>
          
          <div class="form-group">
            <label for="startTime">Start Time:</label>
            <input type="datetime-local" id="startTime" name="startTime" required>
          </div>
          
          <div class="form-group">
            <label for="duration">Duration (minutes):</label>
            <select id="duration" name="duration">
              <option value="30">30 minutes</option>
              <option value="60" selected>1 hour</option>
              <option value="90">1.5 hours</option>
              <option value="120">2 hours</option>
            </select>
          </div>
          
          <div class="form-group">
            <label for="attendees">Attendees (email addresses, separated by commas):</label>
            <textarea id="attendees" name="attendees" rows="3" placeholder="john@example.com, sarah@example.com"></textarea>
          </div>
          
          <div class="form-group">
            <label for="description">Description (optional):</label>
            <textarea id="description" name="description" rows="3"></textarea>
          </div>
          
          <button type="submit">📅 Create Meeting</button>
        </form>
        
        <div id="status"></div>
        
        <div class="meeting-list">
          <h2>📋 Your Meetings</h2>
          <div id="meetingsList"></div>
        </div>
      </div>

      <script>
        // Set default time to next hour
        const now = new Date();
        now.setHours(now.getHours() + 1);
        now.setMinutes(0);
        now.setSeconds(0);
        document.getElementById('startTime').value = now.toISOString().slice(0, 16);

        // Handle form submission
        document.getElementById('meetingForm').addEventListener('submit', async (e) => {
          e.preventDefault();
          
          const formData = new FormData(e.target);
          const meetingData = {
            subject: formData.get('subject'),
            startTime: formData.get('startTime'),
            duration: parseInt(formData.get('duration')),
            attendees: formData.get('attendees').split(',').map(email => email.trim()).filter(email => email),
            description: formData.get('description')
          };

          try {
            const response = await fetch('/api/meetings', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(meetingData)
            });

            const result = await response.json();
            
            if (response.ok) {
              showStatus('Meeting created successfully!', 'success');
              e.target.reset();
              document.getElementById('startTime').value = now.toISOString().slice(0, 16);
              loadMeetings();
            } else {
              showStatus('Error: ' + result.error, 'error');
            }
          } catch (error) {
            showStatus('Error creating meeting: ' + error.message, 'error');
          }
        });

        function showStatus(message, type) {
          const statusDiv = document.getElementById('status');
          statusDiv.innerHTML = '<div class="status ' + type + '">' + message + '</div>';
          setTimeout(() => statusDiv.innerHTML = '', 5000);
        }

        async function loadMeetings() {
          try {
            const response = await fetch('/api/meetings');
            const data = await response.json();
            
            const meetingsList = document.getElementById('meetingsList');
            if (data.meetings && data.meetings.length > 0) {
              meetingsList.innerHTML = data.meetings.map(meeting => `
                <div class="meeting-item">
                  <h3>${meeting.subject}</h3>
                  <p><strong>Time:</strong> ${new Date(meeting.start_time).toLocaleString()}</p>
                  <p><strong>Attendees:</strong> ${meeting.attendees ? meeting.attendees.join(', ') : 'None'}</p>
                  ${meeting.description ? '<p><strong>Description:</strong> ' + meeting.description + '</p>' : ''}
                </div>
              `).join('');
            } else {
              meetingsList.innerHTML = '<p>No meetings scheduled.</p>';
            }
          } catch (error) {
            console.error('Error loading meetings:', error);
          }
        }

        // Load meetings on page load
        loadMeetings();
      </script>
    </body>
    </html>
  `);
});

// API endpoints
app.post('/api/meetings', async (req, res) => {
  try {
    const { subject, startTime, duration, attendees, description } = req.body;
    
    if (!subject || !startTime) {
      return res.status(400).json({ error: 'Subject and start time are required' });
    }

    const startDate = new Date(startTime);
    const endDate = new Date(startDate.getTime() + duration * 60000);

    const meetingData = {
      meetingId: `meeting_${Date.now()}`,
      organizerId: 'local_user',
      subject,
      startTime: startDate.toISOString(),
      endTime: endDate.toISOString(),
      attendees: attendees || [],
      description,
    };

    // Save to database
    await databaseService.saveMeeting(meetingData);

    // Send email notifications if attendees provided
    if (attendees && attendees.length > 0 && config.features.emailNotifications) {
      try {
        await emailService.sendMeetingConfirmation({
          meetingId: meetingData.meetingId,
          subject: meetingData.subject,
          startTime: meetingData.startTime,
          endTime: meetingData.endTime,
          organizer: {
            name: 'Local Scheduler',
            email: config.email.user,
          },
          attendees: attendees.map(email => ({
            name: email.split('@')[0],
            email,
          })),
          description: meetingData.description,
        });
      } catch (emailError) {
        logError('Error sending email notification', emailError as Error);
        // Don't fail the meeting creation if email fails
      }
    }

    // Log the action
    await databaseService.logAuditEvent(
      'local_user',
      'meeting_created',
      { meetingId: meetingData.meetingId, subject: meetingData.subject }
    );

    res.status(201).json({ 
      status: 'Meeting created successfully',
      meetingId: meetingData.meetingId 
    });

  } catch (error) {
    logError('Error creating meeting', error as Error);
    res.status(500).json({ error: 'Internal Server Error' });
  }
});

app.get('/api/meetings', async (req, res) => {
  try {
    const meetings = await databaseService.getMeetingsByOrganizer(
      'local_user',
      new Date().toISOString(),
      new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString() // Next 30 days
    );

    res.json({ meetings });
  } catch (error) {
    logError('Error getting meetings', error as Error);
    res.status(500).json({ error: 'Internal Server Error' });
  }
});

app.post('/api/test-email', async (req, res) => {
  try {
    const { to, subject, message } = req.body;
    
    if (!to || !subject || !message) {
      return res.status(400).json({ error: 'To, subject, and message are required' });
    }

    await emailService.sendCustomEmail(to, subject, message);
    res.json({ status: 'Email sent successfully' });
  } catch (error) {
    logError('Error sending test email', error as Error);
    res.status(500).json({ error: 'Failed to send email' });
  }
});

app.post('/api/notify', async (req, res) => {
  try {
    const { to, subject, message } = req.body;
    
    if (!to || !subject || !message) {
      return res.status(400).json({ error: 'To, subject, and message are required' });
    }

    await emailService.sendCustomEmail(to, subject, message);
    res.json({ status: 'Notification sent successfully' });
  } catch (error) {
    logError('Error sending notification', error as Error);
    res.status(500).json({ error: 'Failed to send notification' });
  }
});

// Error handling middleware
app.use((err: Error, req: express.Request, res: express.Response, next: express.NextFunction) => {
  logError('Express error', err);
  res.status(500).json({ error: 'Internal Server Error' });
});

// 404 handler
app.use((req, res) => {
  res.status(404).json({ error: 'Not Found' });
});

// Graceful shutdown
process.on('SIGTERM', async () => {
  logInfo('SIGTERM received, shutting down gracefully');
  databaseService.close();
  process.exit(0);
});

process.on('SIGINT', async () => {
  logInfo('SIGINT received, shutting down gracefully');
  databaseService.close();
  process.exit(0);
});

// Start server
const PORT = config.server.port;
app.listen(PORT, () => {
  logInfo(`🚀 ${config.bot.displayName} is running on port ${PORT}`);
  logInfo(`🌐 Web interface: http://localhost:${PORT}`);
  logInfo(`📊 Health check: http://localhost:${PORT}/health`);
  logInfo(`🔧 Environment: ${config.server.nodeEnv}`);
  logInfo(`🚫 Mode: Local (No Microsoft services)`);
});

// Handle uncaught exceptions
process.on('uncaughtException', (error) => {
  logError('Uncaught Exception', error);
  process.exit(1);
});

process.on('unhandledRejection', (reason, promise) => {
  logError('Unhandled Rejection', new Error(`Unhandled Rejection at: ${promise}, reason: ${reason}`));
  process.exit(1);
}); 