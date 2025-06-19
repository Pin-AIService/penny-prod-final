import {
  ActivityTypes,
  BotFrameworkAdapter,
  ConversationState,
  MemoryStorage,
  StatePropertyAccessor,
  TurnContext,
  UserState,
} from '@microsoft/botbuilder';
import { SchedulingDialog } from '../dialogs/schedulingDialog';
import { logInfo, logError } from '../utils/logger';
import { databaseService } from '../models/database';

export class BotHandler {
  private conversationState: ConversationState;
  private userState: UserState;
  private dialogState: StatePropertyAccessor;
  private schedulingDialog: SchedulingDialog;

  constructor() {
    // Create conversation and user state with in-memory storage
    this.conversationState = new ConversationState(new MemoryStorage());
    this.userState = new UserState(new MemoryStorage());

    // Create the state property accessor
    this.dialogState = this.conversationState.createProperty('DialogState');

    // Create the main dialog
    this.schedulingDialog = new SchedulingDialog();
  }

  public async onTurn(turnContext: TurnContext): Promise<void> {
    try {
      // Log incoming activity
      if (turnContext.activity.type === ActivityTypes.Message) {
        logInfo('Received message', {
          userId: turnContext.activity.from?.id,
          conversationId: turnContext.activity.conversation?.id,
          text: turnContext.activity.text,
        });
      }

      // Handle different activity types
      switch (turnContext.activity.type) {
        case ActivityTypes.Message:
          await this.onMessage(turnContext);
          break;
        case ActivityTypes.ConversationUpdate:
          await this.onConversationUpdate(turnContext);
          break;
        case ActivityTypes.MembersAdded:
          await this.onMembersAdded(turnContext);
          break;
        default:
          logInfo(`Unhandled activity type: ${turnContext.activity.type}`);
      }

      // Save state changes
      await this.conversationState.saveChanges(turnContext, false);
      await this.userState.saveChanges(turnContext, false);

    } catch (error) {
      logError('Error in bot handler', error as Error);
      
      // Send error message to user
      const errorMessage = 'I encountered an error processing your request. Please try again.';
      await turnContext.sendActivity(errorMessage);
    }
  }

  private async onMessage(turnContext: TurnContext): Promise<void> {
    const text = turnContext.activity.text?.toLowerCase() || '';

    // Check for help commands
    if (text.includes('help') || text === '?' || text === '/help') {
      await this.sendHelpMessage(turnContext);
      return;
    }

    // Check for status commands
    if (text.includes('status') || text === '/status') {
      await this.sendStatusMessage(turnContext);
      return;
    }

    // Check for preferences commands
    if (text.includes('preferences') || text === '/preferences') {
      await this.handlePreferences(turnContext);
      return;
    }

    // Check for quick commands
    if (text.startsWith('/')) {
      await this.handleQuickCommand(turnContext, text);
      return;
    }

    // Default to scheduling dialog
    await this.schedulingDialog.run(turnContext, this.dialogState);
  }

  private async onConversationUpdate(turnContext: TurnContext): Promise<void> {
    logInfo('Conversation update received', {
      conversationId: turnContext.activity.conversation?.id,
      type: turnContext.activity.channelData?.eventType,
    });
  }

  private async onMembersAdded(turnContext: TurnContext): Promise<void> {
    const welcomeMessage = `👋 Welcome to ${turnContext.activity.from?.name || 'PennyTeams'}!

I'm your AI assistant for Microsoft Teams scheduling and calendar management. I can help you with:

📅 **Scheduling meetings** - Create meetings with attendees, locations, and Teams integration
👥 **Checking availability** - See when team members are free
🔄 **Rescheduling meetings** - Move meetings to better times
❌ **Cancelling meetings** - Remove meetings from calendars
📧 **Email notifications** - Send confirmations and reminders

**Quick Commands:**
• Type "help" for detailed assistance
• Type "status" to see your current meetings
• Type "preferences" to manage your settings

**Natural Language Examples:**
• "Schedule a meeting with john@company.com tomorrow at 2 PM"
• "Check if sarah and mike are available this afternoon"
• "Reschedule the project meeting to Friday"

Just start typing naturally, and I'll help you get organized! 🚀`;

    await turnContext.sendActivity(welcomeMessage);

    // Log the welcome event
    await databaseService.logAuditEvent(
      turnContext.activity.from?.id || null,
      'bot_welcome',
      { conversationId: turnContext.activity.conversation?.id }
    );
  }

  private async sendHelpMessage(turnContext: TurnContext): Promise<void> {
    const helpMessage = `🤖 **${turnContext.activity.from?.name || 'PennyTeams'} Help**

**Core Features:**

📅 **Meeting Scheduling**
• Create meetings with natural language
• Add attendees by email or name
• Set locations (physical or Teams)
• Automatic Teams meeting creation
• Email notifications to attendees

👥 **Availability Checking**
• Check individual or group availability
• Find optimal meeting times
• View busy/free time slots
• Cross-timezone support

🔄 **Meeting Management**
• Reschedule existing meetings
• Cancel meetings with notifications
• Update meeting details
• Send reminders

📧 **Communication**
• Professional email templates
• Meeting confirmations
• Update notifications
• Reminder system

**Commands:**
• `/help` - Show this help message
• `/status` - Show your upcoming meetings
• `/preferences` - Manage your settings
• `/schedule` - Start scheduling a meeting
• `/availability` - Check team availability

**Natural Language Examples:**
• "Schedule a 1-hour project review with the team tomorrow at 10 AM"
• "Check if john@company.com and sarah@company.com are free this afternoon"
• "Reschedule the weekly standup to Friday at 2 PM"
• "Cancel the budget meeting"

**Tips:**
• Be specific with times and dates
• Include attendee email addresses
• Mention meeting duration
• Specify location if needed

Need more help? Just ask! 😊`;

    await turnContext.sendActivity(helpMessage);
  }

  private async sendStatusMessage(turnContext: TurnContext): Promise<void> {
    try {
      const userId = turnContext.activity.from?.id;
      if (!userId) {
        await turnContext.sendActivity('I cannot retrieve your status without a user ID.');
        return;
      }

      // Get user's upcoming meetings
      const now = new Date();
      const endOfWeek = new Date();
      endOfWeek.setDate(endOfWeek.getDate() + 7);

      const meetings = await databaseService.getMeetingsByOrganizer(
        userId,
        now.toISOString(),
        endOfWeek.toISOString()
      );

      if (meetings.length === 0) {
        await turnContext.sendActivity('📅 You have no upcoming meetings scheduled for this week.');
        return;
      }

      let statusMessage = '📅 **Your Upcoming Meetings:**\n\n';
      
      meetings.forEach((meeting: any) => {
        const startTime = new Date(meeting.start_time).toLocaleString();
        statusMessage += `• **${meeting.subject}**\n`;
        statusMessage += `  📅 ${startTime}\n`;
        statusMessage += `  👥 ${meeting.attendees?.length || 0} attendees\n`;
        if (meeting.location) {
          statusMessage += `  📍 ${meeting.location}\n`;
        }
        statusMessage += '\n';
      });

      await turnContext.sendActivity(statusMessage);

    } catch (error) {
      logError('Error getting user status', error as Error);
      await turnContext.sendActivity('I encountered an error retrieving your meeting status.');
    }
  }

  private async handlePreferences(turnContext: TurnContext): Promise<void> {
    try {
      const userId = turnContext.activity.from?.id;
      if (!userId) {
        await turnContext.sendActivity('I cannot manage preferences without a user ID.');
        return;
      }

      const preferences = await databaseService.getUserPreferences(userId);
      
      if (!preferences) {
        // Set default preferences
        await databaseService.saveUserPreferences(userId, {
          timezone: 'UTC',
          workingHoursStart: '09:00',
          workingHoursEnd: '17:00',
          emailNotifications: true,
        });

        await turnContext.sendActivity(`✅ Default preferences set for your account. Use "/preferences" again to customize them.`);
      } else {
        const preferencesMessage = `⚙️ **Your Preferences:**

🕐 **Timezone:** ${preferences.timezone}
⏰ **Working Hours:** ${preferences.working_hours_start} - ${preferences.working_hours_end}
📧 **Email Notifications:** ${preferences.email_notifications ? 'Enabled' : 'Disabled'}

To update preferences, please contact your administrator.`;

        await turnContext.sendActivity(preferencesMessage);
      }

    } catch (error) {
      logError('Error handling preferences', error as Error);
      await turnContext.sendActivity('I encountered an error managing your preferences.');
    }
  }

  private async handleQuickCommand(turnContext: TurnContext, command: string): Promise<void> {
    switch (command.toLowerCase()) {
      case '/schedule':
        await turnContext.sendActivity('Let\'s schedule a meeting! What\'s the meeting about?');
        await this.schedulingDialog.run(turnContext, this.dialogState);
        break;
      
      case '/availability':
        await turnContext.sendActivity('I\'ll help you check availability. Who would you like to check?');
        await this.schedulingDialog.run(turnContext, this.dialogState);
        break;
      
      case '/meetings':
        await this.sendStatusMessage(turnContext);
        break;
      
      case '/cancel':
        await turnContext.sendActivity('I\'ll help you cancel a meeting. Which meeting would you like to cancel?');
        await this.schedulingDialog.run(turnContext, this.dialogState);
        break;
      
      default:
        await turnContext.sendActivity(`I don't recognize the command "${command}". Type "help" for available commands.`);
    }
  }

  // Getter for conversation state (used by adapter)
  public get conversationStateAccessor(): StatePropertyAccessor {
    return this.dialogState;
  }
} 