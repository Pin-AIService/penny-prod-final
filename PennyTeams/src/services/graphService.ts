import { Client } from '@microsoft/microsoft-graph-client';
import { ConfidentialClientApplication } from '@azure/msal-node';
import { config } from '../config';
import { logInfo, logError } from '../utils/logger';

export interface CalendarEvent {
  id?: string;
  subject: string;
  start: {
    dateTime: string;
    timeZone: string;
  };
  end: {
    dateTime: string;
    timeZone: string;
  };
  location?: {
    displayName?: string;
  };
  attendees?: Array<{
    emailAddress: {
      address: string;
      name?: string;
    };
    type: 'required' | 'optional' | 'resource';
  }>;
  body?: {
    contentType: 'text' | 'html';
    content: string;
  };
  isOnlineMeeting?: boolean;
  onlineMeetingProvider?: 'teamsForBusiness';
}

export interface UserAvailability {
  userId: string;
  availability: 'free' | 'tentative' | 'busy' | 'oof' | 'workingElsewhere';
  startTime: string;
  endTime: string;
}

export interface UserInfo {
  id: string;
  displayName: string;
  mail: string;
  userPrincipalName: string;
}

export class GraphService {
  private msalClient: ConfidentialClientApplication;
  private graphClient: Client;

  constructor() {
    this.msalClient = new ConfidentialClientApplication({
      auth: {
        clientId: config.graph.clientId,
        clientSecret: config.graph.clientSecret,
        authority: `https://login.microsoftonline.com/${config.graph.tenantId}`,
      },
    });

    this.graphClient = Client.init({
      authProvider: async (done) => {
        try {
          const result = await this.msalClient.acquireTokenByClientCredential({
            scopes: [
              'https://graph.microsoft.com/.default'
            ],
          });
          done(null, result.accessToken);
        } catch (error) {
          logError('Error acquiring token', error as Error);
          done(error as Error, null);
        }
      },
    });
  }

  // User Management
  async getUserInfo(userId: string): Promise<UserInfo> {
    try {
      const user = await this.graphClient
        .api(`/users/${userId}`)
        .select('id,displayName,mail,userPrincipalName')
        .get();

      return {
        id: user.id,
        displayName: user.displayName,
        mail: user.mail,
        userPrincipalName: user.userPrincipalName,
      };
    } catch (error) {
      logError(`Error getting user info for ${userId}`, error as Error);
      throw error;
    }
  }

  async searchUsers(query: string): Promise<UserInfo[]> {
    try {
      const users = await this.graphClient
        .api('/users')
        .filter(`startswith(displayName,'${query}') or startswith(mail,'${query}')`)
        .select('id,displayName,mail,userPrincipalName')
        .top(10)
        .get();

      return users.value.map((user: any) => ({
        id: user.id,
        displayName: user.displayName,
        mail: user.mail,
        userPrincipalName: user.userPrincipalName,
      }));
    } catch (error) {
      logError(`Error searching users with query: ${query}`, error as Error);
      throw error;
    }
  }

  // Calendar Operations
  async getUserCalendar(userId: string, startDate: string, endDate: string): Promise<CalendarEvent[]> {
    try {
      const events = await this.graphClient
        .api(`/users/${userId}/calendarView`)
        .query({
          startDateTime: startDate,
          endDateTime: endDate,
        })
        .select('id,subject,start,end,location,attendees,isOnlineMeeting')
        .get();

      return events.value;
    } catch (error) {
      logError(`Error getting calendar for user ${userId}`, error as Error);
      throw error;
    }
  }

  async checkUserAvailability(
    userIds: string[],
    startTime: string,
    endTime: string,
    timeZone: string = 'UTC'
  ): Promise<UserAvailability[]> {
    try {
      const availabilityRequest = {
        schedules: userIds,
        startTime: {
          dateTime: startTime,
          timeZone: timeZone,
        },
        endTime: {
          dateTime: endTime,
          timeZone: timeZone,
        },
        availabilityViewInterval: 30, // 30-minute intervals
      };

      const result = await this.graphClient
        .api('/me/calendar/getSchedule')
        .post(availabilityRequest);

      const availability: UserAvailability[] = [];
      
      result.value.forEach((schedule: any) => {
        schedule.availabilityView.forEach((slot: string, index: number) => {
          if (slot !== 'free') {
            const slotStart = new Date(startTime);
            slotStart.setMinutes(slotStart.getMinutes() + (index * 30));
            const slotEnd = new Date(slotStart);
            slotEnd.setMinutes(slotEnd.getMinutes() + 30);

            availability.push({
              userId: schedule.scheduleId,
              availability: slot as any,
              startTime: slotStart.toISOString(),
              endTime: slotEnd.toISOString(),
            });
          }
        });
      });

      return availability;
    } catch (error) {
      logError('Error checking user availability', error as Error);
      throw error;
    }
  }

  async createMeeting(
    organizerId: string,
    event: CalendarEvent
  ): Promise<CalendarEvent> {
    try {
      const createdEvent = await this.graphClient
        .api(`/users/${organizerId}/events`)
        .post(event);

      logInfo(`Created meeting: ${createdEvent.subject} for ${organizerId}`);
      return createdEvent;
    } catch (error) {
      logError(`Error creating meeting for ${organizerId}`, error as Error);
      throw error;
    }
  }

  async updateMeeting(
    organizerId: string,
    eventId: string,
    updates: Partial<CalendarEvent>
  ): Promise<CalendarEvent> {
    try {
      const updatedEvent = await this.graphClient
        .api(`/users/${organizerId}/events/${eventId}`)
        .patch(updates);

      logInfo(`Updated meeting: ${updatedEvent.subject} for ${organizerId}`);
      return updatedEvent;
    } catch (error) {
      logError(`Error updating meeting ${eventId} for ${organizerId}`, error as Error);
      throw error;
    }
  }

  async deleteMeeting(organizerId: string, eventId: string): Promise<void> {
    try {
      await this.graphClient
        .api(`/users/${organizerId}/events/${eventId}`)
        .delete();

      logInfo(`Deleted meeting ${eventId} for ${organizerId}`);
    } catch (error) {
      logError(`Error deleting meeting ${eventId} for ${organizerId}`, error as Error);
      throw error;
    }
  }

  async findMeetingTime(
    attendees: string[],
    duration: number, // in minutes
    startDate: string,
    endDate: string,
    timeZone: string = 'UTC'
  ): Promise<{ startTime: string; endTime: string } | null> {
    try {
      const findMeetingTimeRequest = {
        attendees: attendees.map(email => ({ emailAddress: { address: email } })),
        timeConstraint: {
          timeslots: [{
            start: {
              dateTime: startDate,
              timeZone: timeZone,
            },
            end: {
              dateTime: endDate,
              timeZone: timeZone,
            },
          }],
        },
        meetingDuration: `PT${duration}M`,
        maxCandidates: 10,
        isOrganizerOptional: false,
        returnSuggestionReasons: true,
      };

      const result = await this.graphClient
        .api('/me/findMeetingTimes')
        .post(findMeetingTimeRequest);

      if (result.meetingTimeSuggestions && result.meetingTimeSuggestions.length > 0) {
        const suggestion = result.meetingTimeSuggestions[0];
        return {
          startTime: suggestion.meetingTimeSlot.start.dateTime,
          endTime: suggestion.meetingTimeSlot.end.dateTime,
        };
      }

      return null;
    } catch (error) {
      logError('Error finding meeting time', error as Error);
      throw error;
    }
  }

  // Teams Integration
  async sendTeamsMessage(
    teamId: string,
    channelId: string,
    message: string
  ): Promise<void> {
    try {
      await this.graphClient
        .api(`/teams/${teamId}/channels/${channelId}/messages`)
        .post({
          body: {
            content: message,
          },
        });

      logInfo(`Sent Teams message to channel ${channelId} in team ${teamId}`);
    } catch (error) {
      logError(`Error sending Teams message to channel ${channelId}`, error as Error);
      throw error;
    }
  }

  async getTeamsChannels(teamId: string): Promise<any[]> {
    try {
      const channels = await this.graphClient
        .api(`/teams/${teamId}/channels`)
        .get();

      return channels.value;
    } catch (error) {
      logError(`Error getting channels for team ${teamId}`, error as Error);
      throw error;
    }
  }

  // Email Operations
  async sendEmail(
    senderId: string,
    toRecipients: string[],
    subject: string,
    body: string,
    isHtml: boolean = true
  ): Promise<void> {
    try {
      await this.graphClient
        .api(`/users/${senderId}/sendMail`)
        .post({
          message: {
            subject: subject,
            body: {
              contentType: isHtml ? 'HTML' : 'Text',
              content: body,
            },
            toRecipients: toRecipients.map(email => ({
              emailAddress: {
                address: email,
              },
            })),
          },
        });

      logInfo(`Sent email from ${senderId} to ${toRecipients.join(', ')}`);
    } catch (error) {
      logError(`Error sending email from ${senderId}`, error as Error);
      throw error;
    }
  }

  // Room and Resource Management
  async getRooms(): Promise<any[]> {
    try {
      const rooms = await this.graphClient
        .api('/places/microsoft.graph.room')
        .get();

      return rooms.value;
    } catch (error) {
      logError('Error getting rooms', error as Error);
      throw error;
    }
  }

  async getRoomAvailability(
    roomEmail: string,
    startTime: string,
    endTime: string
  ): Promise<any> {
    try {
      const availability = await this.graphClient
        .api(`/users/${roomEmail}/calendarView`)
        .query({
          startDateTime: startTime,
          endDateTime: endTime,
        })
        .get();

      return availability.value;
    } catch (error) {
      logError(`Error getting availability for room ${roomEmail}`, error as Error);
      throw error;
    }
  }
}

// Export singleton instance
export const graphService = new GraphService(); 