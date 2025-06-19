import {
  ComponentDialog,
  DialogSet,
  DialogState,
  DialogTurnResult,
  TextPrompt,
  ChoicePrompt,
  ConfirmPrompt,
  WaterfallDialog,
  WaterfallStepContext,
} from '@microsoft/botbuilder-dialogs';
import { ActivityTypes, InputHints, TurnContext } from '@microsoft/botbuilder';
import { graphService } from '../services/graphService';
import { emailService } from '../services/emailService';
import { databaseService } from '../models/database';
import { logInfo, logError } from '../utils/logger';
import moment from 'moment-timezone';

export class SchedulingDialog extends ComponentDialog {
  private static readonly TEXT_PROMPT = 'TextPrompt';
  private static readonly CHOICE_PROMPT = 'ChoicePrompt';
  private static readonly CONFIRM_PROMPT = 'ConfirmPrompt';

  constructor() {
    super(SchedulingDialog.name);

    this.addDialog(new TextPrompt(SchedulingDialog.TEXT_PROMPT))
      .addDialog(new ChoicePrompt(SchedulingDialog.CHOICE_PROMPT))
      .addDialog(new ConfirmPrompt(SchedulingDialog.CONFIRM_PROMPT))
      .addDialog(new WaterfallDialog('SchedulingWaterfall', [
        this.introStep.bind(this),
        this.identifyIntentStep.bind(this),
        this.gatherMeetingDetailsStep.bind(this),
        this.confirmMeetingStep.bind(this),
        this.createMeetingStep.bind(this),
      ]));

    this.initialDialogId = 'SchedulingWaterfall';
  }

  public async run(turnContext: TurnContext, accessor: any): Promise<DialogTurnResult> {
    const dialogSet = new DialogSet(accessor);
    dialogSet.add(this);

    const dialogContext = await dialogSet.createContext(turnContext);
    const results = await dialogContext.continueDialog();
    if (results.status === DialogTurnResult.empty) {
      await dialogContext.beginDialog(this.id);
    }
    return results;
  }

  private async introStep(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const welcomeMessage = `Hello! I'm ${stepContext.context.activity.from.name || 'PennyTeams'}, your scheduling assistant. I can help you with:

• 📅 Scheduling meetings
• 👥 Checking availability
• 🔄 Rescheduling meetings
• ❌ Cancelling meetings
• 📧 Sending meeting notifications

What would you like to do today?`;

    await stepContext.context.sendActivity(welcomeMessage, welcomeMessage, InputHints.ExpectingInput);
    return { status: DialogTurnResult.waiting };
  }

  private async identifyIntentStep(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const userInput = stepContext.context.activity.text.toLowerCase();
    
    // Simple intent recognition
    if (userInput.includes('schedule') || userInput.includes('book') || userInput.includes('create')) {
      stepContext.values.intent = 'schedule';
      return await stepContext.next();
    } else if (userInput.includes('available') || userInput.includes('free') || userInput.includes('check')) {
      stepContext.values.intent = 'check_availability';
      return await stepContext.next();
    } else if (userInput.includes('reschedule') || userInput.includes('move') || userInput.includes('change')) {
      stepContext.values.intent = 'reschedule';
      return await stepContext.next();
    } else if (userInput.includes('cancel') || userInput.includes('delete')) {
      stepContext.values.intent = 'cancel';
      return await stepContext.next();
    } else {
      // Default to scheduling
      stepContext.values.intent = 'schedule';
      return await stepContext.next();
    }
  }

  private async gatherMeetingDetailsStep(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const intent = stepContext.values.intent;

    switch (intent) {
      case 'schedule':
        return await this.gatherScheduleDetails(stepContext);
      case 'check_availability':
        return await this.gatherAvailabilityDetails(stepContext);
      case 'reschedule':
        return await this.gatherRescheduleDetails(stepContext);
      case 'cancel':
        return await this.gatherCancelDetails(stepContext);
      default:
        return await this.gatherScheduleDetails(stepContext);
    }
  }

  private async gatherScheduleDetails(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const prompt = `Great! Let's schedule a meeting. I'll need some details:

1. **Meeting subject/title**
2. **Date and time** (e.g., "tomorrow at 2 PM" or "Friday 10 AM")
3. **Duration** (e.g., "1 hour" or "30 minutes")
4. **Attendees** (email addresses or names)
5. **Location** (optional - can be physical or Teams meeting)

You can provide all details at once or I'll ask for them one by one. What's the meeting about?`;

    await stepContext.context.sendActivity(prompt, prompt, InputHints.ExpectingInput);
    return { status: DialogTurnResult.waiting };
  }

  private async gatherAvailabilityDetails(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const prompt = `I'll help you check availability. Please provide:

1. **Who** to check (email addresses or names)
2. **When** to check (e.g., "tomorrow", "this week", "next Monday")

For example: "Check if john@company.com and sarah@company.com are available tomorrow"`;

    await stepContext.context.sendActivity(prompt, prompt, InputHints.ExpectingInput);
    return { status: DialogTurnResult.waiting };
  }

  private async gatherRescheduleDetails(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const prompt = `I'll help you reschedule a meeting. Please provide:

1. **Meeting subject** or **meeting ID**
2. **New date and time**

For example: "Reschedule the project meeting to tomorrow at 3 PM"`;

    await stepContext.context.sendActivity(prompt, prompt, InputHints.ExpectingInput);
    return { status: DialogTurnResult.waiting };
  }

  private async gatherCancelDetails(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const prompt = `I'll help you cancel a meeting. Please provide:

1. **Meeting subject** or **meeting ID**

For example: "Cancel the project meeting"`;

    await stepContext.context.sendActivity(prompt, prompt, InputHints.ExpectingInput);
    return { status: DialogTurnResult.waiting };
  }

  private async confirmMeetingStep(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const userInput = stepContext.context.activity.text;
    const intent = stepContext.values.intent;

    try {
      switch (intent) {
        case 'schedule':
          return await this.processScheduleRequest(stepContext, userInput);
        case 'check_availability':
          return await this.processAvailabilityRequest(stepContext, userInput);
        case 'reschedule':
          return await this.processRescheduleRequest(stepContext, userInput);
        case 'cancel':
          return await this.processCancelRequest(stepContext, userInput);
        default:
          return await this.processScheduleRequest(stepContext, userInput);
      }
    } catch (error) {
      logError('Error processing user request', error as Error);
      await stepContext.context.sendActivity('I encountered an error processing your request. Please try again.');
      return await stepContext.endDialog();
    }
  }

  private async processScheduleRequest(stepContext: WaterfallStepContext, userInput: string): Promise<DialogTurnResult> {
    // Parse meeting details from user input
    const meetingDetails = this.parseMeetingDetails(userInput);
    
    if (!meetingDetails.subject || !meetingDetails.startTime) {
      await stepContext.context.sendActivity('I need more information to schedule the meeting. Please provide the subject and time.');
      return await stepContext.replaceDialog(this.id);
    }

    stepContext.values.meetingDetails = meetingDetails;

    const confirmationMessage = this.createMeetingConfirmationMessage(meetingDetails);
    await stepContext.context.sendActivity(confirmationMessage);

    return await stepContext.prompt(SchedulingDialog.CONFIRM_PROMPT, {
      prompt: 'Should I proceed with scheduling this meeting?',
    });
  }

  private async processAvailabilityRequest(stepContext: WaterfallStepContext, userInput: string): Promise<DialogTurnResult> {
    // Parse availability request
    const availabilityRequest = this.parseAvailabilityRequest(userInput);
    
    if (!availabilityRequest.attendees || !availabilityRequest.timeRange) {
      await stepContext.context.sendActivity('I need more information to check availability. Please provide attendees and time range.');
      return await stepContext.replaceDialog(this.id);
    }

    try {
      const availability = await graphService.checkUserAvailability(
        availabilityRequest.attendees,
        availabilityRequest.timeRange.start,
        availabilityRequest.timeRange.end
      );

      const availabilityMessage = this.createAvailabilityMessage(availability);
      await stepContext.context.sendActivity(availabilityMessage);

      return await stepContext.endDialog();
    } catch (error) {
      logError('Error checking availability', error as Error);
      await stepContext.context.sendActivity('I encountered an error checking availability. Please try again.');
      return await stepContext.endDialog();
    }
  }

  private async processRescheduleRequest(stepContext: WaterfallStepContext, userInput: string): Promise<DialogTurnResult> {
    // Parse reschedule request
    const rescheduleDetails = this.parseRescheduleRequest(userInput);
    
    if (!rescheduleDetails.meetingSubject || !rescheduleDetails.newTime) {
      await stepContext.context.sendActivity('I need more information to reschedule the meeting. Please provide the meeting subject and new time.');
      return await stepContext.replaceDialog(this.id);
    }

    // For now, just acknowledge the request
    await stepContext.context.sendActivity(`I understand you want to reschedule "${rescheduleDetails.meetingSubject}" to ${rescheduleDetails.newTime}. This feature is coming soon!`);
    return await stepContext.endDialog();
  }

  private async processCancelRequest(stepContext: WaterfallStepContext, userInput: string): Promise<DialogTurnResult> {
    // Parse cancel request
    const cancelDetails = this.parseCancelRequest(userInput);
    
    if (!cancelDetails.meetingSubject) {
      await stepContext.context.sendActivity('I need more information to cancel the meeting. Please provide the meeting subject.');
      return await stepContext.replaceDialog(this.id);
    }

    // For now, just acknowledge the request
    await stepContext.context.sendActivity(`I understand you want to cancel "${cancelDetails.meetingSubject}". This feature is coming soon!`);
    return await stepContext.endDialog();
  }

  private async createMeetingStep(stepContext: WaterfallStepContext): Promise<DialogTurnResult> {
    const confirmed = stepContext.result;
    
    if (confirmed) {
      const meetingDetails = stepContext.values.meetingDetails;
      
      try {
        // Create meeting using Graph API
        const createdMeeting = await graphService.createMeeting(
          stepContext.context.activity.from.id,
          {
            subject: meetingDetails.subject,
            start: {
              dateTime: meetingDetails.startTime,
              timeZone: 'UTC',
            },
            end: {
              dateTime: meetingDetails.endTime,
              timeZone: 'UTC',
            },
            location: meetingDetails.location ? {
              displayName: meetingDetails.location,
            } : undefined,
            attendees: meetingDetails.attendees?.map(email => ({
              emailAddress: { address: email },
              type: 'required' as const,
            })),
            body: meetingDetails.description ? {
              contentType: 'text',
              content: meetingDetails.description,
            } : undefined,
            isOnlineMeeting: true,
            onlineMeetingProvider: 'teamsForBusiness',
          }
        );

        // Save to database
        await databaseService.saveMeeting({
          meetingId: createdMeeting.id!,
          organizerId: stepContext.context.activity.from.id,
          subject: createdMeeting.subject,
          startTime: createdMeeting.start.dateTime,
          endTime: createdMeeting.end.dateTime,
          location: createdMeeting.location?.displayName,
          attendees: meetingDetails.attendees,
          description: createdMeeting.body?.content,
        });

        // Send email notifications
        if (meetingDetails.attendees && meetingDetails.attendees.length > 0) {
          await emailService.sendMeetingConfirmation({
            meetingId: createdMeeting.id!,
            subject: createdMeeting.subject,
            startTime: createdMeeting.start.dateTime,
            endTime: createdMeeting.end.dateTime,
            location: createdMeeting.location?.displayName,
            organizer: {
              name: stepContext.context.activity.from.name || 'Unknown',
              email: stepContext.context.activity.from.id,
            },
            attendees: meetingDetails.attendees.map(email => ({
              name: email.split('@')[0],
              email,
            })),
            description: createdMeeting.body?.content,
            joinUrl: createdMeeting.onlineMeeting?.joinUrl,
          });
        }

        await stepContext.context.sendActivity(`✅ Meeting scheduled successfully! I've sent confirmation emails to all attendees.`);
        
        // Log the action
        await databaseService.logAuditEvent(
          stepContext.context.activity.from.id,
          'meeting_created',
          { meetingId: createdMeeting.id, subject: createdMeeting.subject }
        );

      } catch (error) {
        logError('Error creating meeting', error as Error);
        await stepContext.context.sendActivity('I encountered an error creating the meeting. Please try again.');
      }
    } else {
      await stepContext.context.sendActivity('Meeting scheduling cancelled.');
    }

    return await stepContext.endDialog();
  }

  // Helper methods for parsing user input
  private parseMeetingDetails(userInput: string): any {
    // Simple parsing - in a real implementation, you'd use NLP
    const details: any = {};
    
    // Extract subject (everything before "at" or "on")
    const subjectMatch = userInput.match(/^(.*?)(?:\s+(?:at|on|for)\s+)/i);
    if (subjectMatch) {
      details.subject = subjectMatch[1].trim();
    }

    // Extract time
    const timeMatch = userInput.match(/(?:at|on)\s+([^,]+)/i);
    if (timeMatch) {
      details.startTime = this.parseTime(timeMatch[1]);
    }

    // Extract attendees (emails)
    const emailMatches = userInput.match(/\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b/g);
    if (emailMatches) {
      details.attendees = emailMatches;
    }

    return details;
  }

  private parseAvailabilityRequest(userInput: string): any {
    const request: any = {};
    
    // Extract attendees
    const emailMatches = userInput.match(/\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b/g);
    if (emailMatches) {
      request.attendees = emailMatches;
    }

    // Extract time range
    const timeMatch = userInput.match(/(?:available|free)\s+(.+)/i);
    if (timeMatch) {
      request.timeRange = this.parseTimeRange(timeMatch[1]);
    }

    return request;
  }

  private parseRescheduleRequest(userInput: string): any {
    const request: any = {};
    
    // Extract meeting subject
    const subjectMatch = userInput.match(/reschedule\s+(.+?)\s+to/i);
    if (subjectMatch) {
      request.meetingSubject = subjectMatch[1].trim();
    }

    // Extract new time
    const timeMatch = userInput.match(/to\s+(.+)/i);
    if (timeMatch) {
      request.newTime = timeMatch[1].trim();
    }

    return request;
  }

  private parseCancelRequest(userInput: string): any {
    const request: any = {};
    
    // Extract meeting subject
    const subjectMatch = userInput.match(/cancel\s+(.+)/i);
    if (subjectMatch) {
      request.meetingSubject = subjectMatch[1].trim();
    }

    return request;
  }

  private parseTime(timeString: string): string {
    // Simple time parsing - in a real implementation, you'd use a more robust library
    const now = moment();
    
    if (timeString.includes('tomorrow')) {
      return now.add(1, 'day').format('YYYY-MM-DDTHH:mm:ss');
    } else if (timeString.includes('today')) {
      return now.format('YYYY-MM-DDTHH:mm:ss');
    }
    
    // Default to current time + 1 hour
    return now.add(1, 'hour').format('YYYY-MM-DDTHH:mm:ss');
  }

  private parseTimeRange(timeString: string): any {
    const now = moment();
    
    if (timeString.includes('tomorrow')) {
      const tomorrow = now.add(1, 'day');
      return {
        start: tomorrow.startOf('day').format('YYYY-MM-DDTHH:mm:ss'),
        end: tomorrow.endOf('day').format('YYYY-MM-DDTHH:mm:ss'),
      };
    }
    
    // Default to today
    return {
      start: now.startOf('day').format('YYYY-MM-DDTHH:mm:ss'),
      end: now.endOf('day').format('YYYY-MM-DDTHH:mm:ss'),
    };
  }

  private createMeetingConfirmationMessage(meetingDetails: any): string {
    return `📋 **Meeting Summary:**

**Subject:** ${meetingDetails.subject || 'TBD'}
**Date/Time:** ${meetingDetails.startTime || 'TBD'}
**Attendees:** ${meetingDetails.attendees?.join(', ') || 'TBD'}
${meetingDetails.location ? `**Location:** ${meetingDetails.location}` : ''}

Please confirm if this looks correct.`;
  }

  private createAvailabilityMessage(availability: any[]): string {
    if (availability.length === 0) {
      return '✅ Everyone appears to be available during the requested time!';
    }

    let message = '📅 **Availability Check Results:**\n\n';
    availability.forEach(item => {
      message += `• ${item.userId}: ${item.availability} (${item.startTime} - ${item.endTime})\n`;
    });

    return message;
  }
} 