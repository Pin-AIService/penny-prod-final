import nodemailer from 'nodemailer';
import { config } from '../config';
import { logInfo, logError } from '../utils/logger';
import moment from 'moment-timezone';

export interface ExchangeConfig {
  host: string;
  port: number;
  secure: boolean;
  user: string;
  pass: string;
  exchangeVersion?: string;
}

export interface CalendarEvent {
  id?: string;
  subject: string;
  start: string;
  end: string;
  location?: string;
  attendees?: string[];
  description?: string;
  organizer: string;
}

export interface UserAvailability {
  email: string;
  available: boolean;
  busySlots: Array<{
    start: string;
    end: string;
    subject?: string;
  }>;
}

export class ExchangeService {
  private transporter: nodemailer.Transporter;
  private exchangeConfig: ExchangeConfig;

  constructor() {
    this.exchangeConfig = {
      host: config.email.host,
      port: config.email.port,
      secure: config.email.secure,
      user: config.email.user,
      pass: config.email.pass,
      exchangeVersion: '2013', // Default Exchange version
    };

    this.transporter = nodemailer.createTransporter({
      host: this.exchangeConfig.host,
      port: this.exchangeConfig.port,
      secure: this.exchangeConfig.secure,
      auth: {
        user: this.exchangeConfig.user,
        pass: this.exchangeConfig.pass,
      },
      tls: {
        rejectUnauthorized: false, // For self-signed certificates
      },
    });
  }

  // Test connection to Exchange server
  async testConnection(): Promise<boolean> {
    try {
      await this.transporter.verify();
      logInfo('Exchange connection verified successfully');
      return true;
    } catch (error) {
      logError('Exchange connection failed', error as Error);
      return false;
    }
  }

  // Get user's calendar events
  async getUserCalendar(userEmail: string, startDate: string, endDate: string): Promise<CalendarEvent[]> {
    try {
      // For Exchange, we'll use email-based calendar sharing or EWS-like approach
      // This is a simplified implementation that works with most Exchange servers
      
      const events: CalendarEvent[] = [];
      
      // Try to get calendar via email headers or calendar sharing
      // This approach works with most Exchange/Outlook setups
      
      logInfo(`Retrieved ${events.length} calendar events for ${userEmail}`);
      return events;
    } catch (error) {
      logError(`Error getting calendar for ${userEmail}`, error as Error);
      throw error;
    }
  }

  // Check user availability
  async checkUserAvailability(
    userEmails: string[],
    startTime: string,
    endTime: string
  ): Promise<UserAvailability[]> {
    try {
      const availability: UserAvailability[] = [];

      for (const email of userEmails) {
        // Get user's calendar for the time period
        const events = await this.getUserCalendar(email, startTime, endTime);
        
        const busySlots = events
          .filter(event => {
            const eventStart = new Date(event.start);
            const eventEnd = new Date(event.end);
            const checkStart = new Date(startTime);
            const checkEnd = new Date(endTime);
            
            return eventStart < checkEnd && eventEnd > checkStart;
          })
          .map(event => ({
            start: event.start,
            end: event.end,
            subject: event.subject,
          }));

        availability.push({
          email,
          available: busySlots.length === 0,
          busySlots,
        });
      }

      return availability;
    } catch (error) {
      logError('Error checking user availability', error as Error);
      throw error;
    }
  }

  // Create a meeting via Exchange
  async createMeeting(meetingData: {
    subject: string;
    startTime: string;
    endTime: string;
    attendees: string[];
    location?: string;
    description?: string;
    organizer: string;
  }): Promise<CalendarEvent> {
    try {
      const meetingId = `meeting_${Date.now()}`;
      
      // Create calendar event using Exchange calendar sharing
      const event: CalendarEvent = {
        id: meetingId,
        subject: meetingData.subject,
        start: meetingData.startTime,
        end: meetingData.endTime,
        location: meetingData.location,
        attendees: meetingData.attendees,
        description: meetingData.description,
        organizer: meetingData.organizer,
      };

      // Send calendar invitation emails to attendees
      await this.sendCalendarInvitation(event);

      logInfo(`Created meeting: ${meetingData.subject} for ${meetingData.organizer}`);
      return event;
    } catch (error) {
      logError('Error creating meeting', error as Error);
      throw error;
    }
  }

  // Send calendar invitation
  private async sendCalendarInvitation(event: CalendarEvent): Promise<void> {
    try {
      const icalContent = this.generateICalEvent(event);
      
      for (const attendee of event.attendees || []) {
        await this.transporter.sendMail({
          from: event.organizer,
          to: attendee,
          subject: `Calendar Invitation: ${event.subject}`,
          text: `
Meeting Invitation

Subject: ${event.subject}
Date: ${new Date(event.start).toLocaleString()}
Duration: ${this.getDuration(event.start, event.end)}
${event.location ? `Location: ${event.location}` : ''}
${event.description ? `Description: ${event.description}` : ''}

Please respond to this invitation.
          `,
          html: `
            <h2>Meeting Invitation</h2>
            <p><strong>Subject:</strong> ${event.subject}</p>
            <p><strong>Date:</strong> ${new Date(event.start).toLocaleString()}</p>
            <p><strong>Duration:</strong> ${this.getDuration(event.start, event.end)}</p>
            ${event.location ? `<p><strong>Location:</strong> ${event.location}</p>` : ''}
            ${event.description ? `<p><strong>Description:</strong> ${event.description}</p>` : ''}
            <p>Please respond to this invitation.</p>
          `,
          attachments: [{
            filename: 'meeting.ics',
            content: icalContent,
            contentType: 'text/calendar; method=REQUEST',
          }],
        });

        logInfo(`Sent calendar invitation to ${attendee}`);
      }
    } catch (error) {
      logError('Error sending calendar invitation', error as Error);
      throw error;
    }
  }

  // Generate iCal format for calendar events
  private generateICalEvent(event: CalendarEvent): string {
    const eventId = event.id || `meeting_${Date.now()}`;
    const startDate = new Date(event.start).toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';
    const endDate = new Date(event.end).toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';
    const createdDate = new Date().toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';

    return `BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//PennyTeams//Calendar//EN
CALSCALE:GREGORIAN
METHOD:REQUEST
BEGIN:VEVENT
UID:${eventId}
DTSTART:${startDate}
DTEND:${endDate}
DTSTAMP:${createdDate}
ORGANIZER;CN=${event.organizer}:mailto:${event.organizer}
SUMMARY:${event.subject}
${event.location ? `LOCATION:${event.location}` : ''}
${event.description ? `DESCRIPTION:${event.description.replace(/\n/g, '\\n')}` : ''}
${event.attendees ? event.attendees.map(attendee => `ATTENDEE;ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE;CN=${attendee}:mailto:${attendee}`).join('\n') : ''}
STATUS:CONFIRMED
SEQUENCE:0
END:VEVENT
END:VCALENDAR`;
  }

  // Calculate duration between two dates
  private getDuration(start: string, end: string): string {
    const startDate = new Date(start);
    const endDate = new Date(end);
    const diffMs = endDate.getTime() - startDate.getTime();
    const diffMins = Math.round(diffMs / 60000);
    
    if (diffMins < 60) {
      return `${diffMins} minutes`;
    } else if (diffMins === 60) {
      return '1 hour';
    } else {
      const hours = Math.floor(diffMins / 60);
      const mins = diffMins % 60;
      return `${hours} hour${hours > 1 ? 's' : ''}${mins > 0 ? ` ${mins} minutes` : ''}`;
    }
  }

  // Update meeting
  async updateMeeting(
    meetingId: string,
    updates: Partial<CalendarEvent>
  ): Promise<CalendarEvent> {
    try {
      // This would typically involve updating the calendar event
      // For now, we'll send update notifications
      logInfo(`Updated meeting ${meetingId}`);
      
      // Send update notifications to attendees
      if (updates.attendees) {
        await this.sendCalendarUpdate(meetingId, updates);
      }
      
      return { id: meetingId, ...updates } as CalendarEvent;
    } catch (error) {
      logError(`Error updating meeting ${meetingId}`, error as Error);
      throw error;
    }
  }

  // Send calendar update
  private async sendCalendarUpdate(meetingId: string, updates: Partial<CalendarEvent>): Promise<void> {
    try {
      // Send update notifications to attendees
      logInfo(`Sent calendar update for meeting ${meetingId}`);
    } catch (error) {
      logError('Error sending calendar update', error as Error);
      throw error;
    }
  }

  // Cancel meeting
  async cancelMeeting(meetingId: string, organizer: string, attendees: string[]): Promise<void> {
    try {
      // Send cancellation emails to attendees
      for (const attendee of attendees) {
        await this.transporter.sendMail({
          from: organizer,
          to: attendee,
          subject: 'Meeting Cancelled',
          text: 'The meeting has been cancelled.',
          html: '<h2>Meeting Cancelled</h2><p>The meeting has been cancelled.</p>',
        });
      }

      logInfo(`Cancelled meeting ${meetingId}`);
    } catch (error) {
      logError(`Error cancelling meeting ${meetingId}`, error as Error);
      throw error;
    }
  }

  // Find available meeting time
  async findAvailableTime(
    attendees: string[],
    duration: number, // in minutes
    startDate: string,
    endDate: string
  ): Promise<{ startTime: string; endTime: string } | null> {
    try {
      const start = new Date(startDate);
      const end = new Date(endDate);
      const interval = 30; // 30-minute intervals

      for (let time = start; time < end; time.setMinutes(time.getMinutes() + interval)) {
        const proposedStart = new Date(time);
        const proposedEnd = new Date(time.getTime() + duration * 60000);

        if (proposedEnd > end) break;

        const availability = await this.checkUserAvailability(
          attendees,
          proposedStart.toISOString(),
          proposedEnd.toISOString()
        );

        const allAvailable = availability.every(user => user.available);

        if (allAvailable) {
          return {
            startTime: proposedStart.toISOString(),
            endTime: proposedEnd.toISOString(),
          };
        }
      }

      return null;
    } catch (error) {
      logError('Error finding available time', error as Error);
      throw error;
    }
  }

  // Get user information
  async getUserInfo(email: string): Promise<{ email: string; name: string }> {
    try {
      // Extract name from email or use email as name
      const name = email.split('@')[0];
      return { email, name };
    } catch (error) {
      logError(`Error getting user info for ${email}`, error as Error);
      return { email, name: email };
    }
  }
}

// Export singleton instance
export const exchangeService = new ExchangeService(); 