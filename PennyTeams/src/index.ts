import express from 'express';
import { BotFrameworkAdapter } from '@microsoft/botbuilder';
import { config, validateConfig } from './config';
import { BotHandler } from './handlers/botHandler';
import { logInfo, logError } from './utils/logger';
import { databaseService } from './models/database';
import helmet from 'helmet';
import cors from 'cors';
import compression from 'compression';

// Validate configuration
validateConfig();

// Create Express app
const app = express();

// Security middleware
app.use(helmet());
app.use(cors());
app.use(compression());

// Parse JSON bodies
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

// Create bot adapter
const adapter = new BotFrameworkAdapter({
  appId: config.microsoft.appId,
  appPassword: config.microsoft.appPassword,
});

// Error handler for bot adapter
adapter.onTurnError = async (context, error) => {
  logError('Bot adapter error', error);
  
  // Send error message to user
  await context.sendActivity('I encountered an error. Please try again.');
  
  // Send a trace activity
  await context.sendTraceActivity(
    'OnTurnError Trace',
    error.message,
    'https://www.botframework.com/schemas/error',
    'TurnError'
  );
};

// Create bot handler
const botHandler = new BotHandler();

// Health check endpoint
app.get('/health', (req, res) => {
  res.status(200).json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    version: '1.0.0',
    botName: config.bot.name,
  });
});

// Bot endpoint
app.post('/api/messages', async (req, res) => {
  try {
    await adapter.processActivity(req, res, async (context) => {
      await botHandler.onTurn(context);
    });
  } catch (error) {
    logError('Error processing activity', error as Error);
    res.status(500).send('Internal Server Error');
  }
});

// Teams endpoint for proactive messages
app.post('/api/teams/messages', async (req, res) => {
  try {
    const { teamId, channelId, message } = req.body;
    
    if (!teamId || !channelId || !message) {
      return res.status(400).json({ error: 'Missing required parameters' });
    }

    // This would require additional setup for proactive messaging
    // For now, just acknowledge the request
    logInfo('Proactive message request received', { teamId, channelId, message });
    
    res.status(200).json({ status: 'Message queued for delivery' });
  } catch (error) {
    logError('Error handling proactive message', error as Error);
    res.status(500).json({ error: 'Internal Server Error' });
  }
});

// API endpoints for external integrations
app.get('/api/meetings/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const { startDate, endDate } = req.query;

    const meetings = await databaseService.getMeetingsByOrganizer(
      userId,
      startDate as string || new Date().toISOString(),
      endDate as string || new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString()
    );

    res.json({ meetings });
  } catch (error) {
    logError('Error getting meetings', error as Error);
    res.status(500).json({ error: 'Internal Server Error' });
  }
});

app.post('/api/meetings', async (req, res) => {
  try {
    const meetingData = req.body;
    
    if (!meetingData.organizerId || !meetingData.subject || !meetingData.startTime) {
      return res.status(400).json({ error: 'Missing required meeting data' });
    }

    await databaseService.saveMeeting(meetingData);
    res.status(201).json({ status: 'Meeting saved successfully' });
  } catch (error) {
    logError('Error saving meeting', error as Error);
    res.status(500).json({ error: 'Internal Server Error' });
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
  
  // Close database connection
  databaseService.close();
  
  process.exit(0);
});

process.on('SIGINT', async () => {
  logInfo('SIGINT received, shutting down gracefully');
  
  // Close database connection
  databaseService.close();
  
  process.exit(0);
});

// Start server
const PORT = config.server.port;
app.listen(PORT, () => {
  logInfo(`🚀 ${config.bot.displayName} is running on port ${PORT}`);
  logInfo(`📊 Health check: http://localhost:${PORT}/health`);
  logInfo(`🤖 Bot endpoint: http://localhost:${PORT}/api/messages`);
  logInfo(`🔧 Environment: ${config.server.nodeEnv}`);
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