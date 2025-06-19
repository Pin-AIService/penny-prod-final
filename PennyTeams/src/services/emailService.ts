import nodemailer from 'nodemailer';
import { config } from '../config';
import { logInfo, logError } from '../utils/logger';

export interface EmailTemplate {
  subject: string;
  htmlBody: string;
  textBody: string;
}

export interface MeetingEmailData {
  meetingId: string;
  subject: string;
  startTime: string;
  endTime: string;
  location?: string;
  organizer: {
    name: string;
    email: string;
  };
  attendees: Array<{
    name: string;
    email: string;
  }>;
  description?: string;
  joinUrl?: string;
}

export class EmailService {
  private transporter: nodemailer.Transporter;

  constructor() {
    this.transporter = nodemailer.createTransporter({
      host: config.email.host,
      port: config.email.port,
      secure: config.email.secure,
      auth: {
        user: config.email.user,
        pass: config.email.pass,
      },
    });
  }

  // Verify email configuration
  async verifyConnection(): Promise<boolean> {
    try {
      await this.transporter.verify();
      logInfo('Email service connection verified');
      return true;
    } catch (error) {
      logError('Email service connection failed', error as Error);
      return false;
    }
  }

  // Meeting confirmation email
  async sendMeetingConfirmation(data: MeetingEmailData): Promise<void> {
    const template = this.createMeetingConfirmationTemplate(data);
    
    for (const attendee of data.attendees) {
      try {
        await this.transporter.sendMail({
          from: `"${config.bot.displayName}" <${config.email.user}>`,
          to: attendee.email,
          subject: template.subject,
          html: template.htmlBody,
          text: template.textBody,
        });

        logInfo(`Sent meeting confirmation to ${attendee.email}`);
      } catch (error) {
        logError(`Error sending meeting confirmation to ${attendee.email}`, error as Error);
        throw error;
      }
    }
  }

  // Meeting update notification
  async sendMeetingUpdate(data: MeetingEmailData): Promise<void> {
    const template = this.createMeetingUpdateTemplate(data);
    
    for (const attendee of data.attendees) {
      try {
        await this.transporter.sendMail({
          from: `"${config.bot.displayName}" <${config.email.user}>`,
          to: attendee.email,
          subject: template.subject,
          html: template.htmlBody,
          text: template.textBody,
        });

        logInfo(`Sent meeting update to ${attendee.email}`);
      } catch (error) {
        logError(`Error sending meeting update to ${attendee.email}`, error as Error);
        throw error;
      }
    }
  }

  // Meeting cancellation notification
  async sendMeetingCancellation(data: MeetingEmailData): Promise<void> {
    const template = this.createMeetingCancellationTemplate(data);
    
    for (const attendee of data.attendees) {
      try {
        await this.transporter.sendMail({
          from: `"${config.bot.displayName}" <${config.email.user}>`,
          to: attendee.email,
          subject: template.subject,
          html: template.htmlBody,
          text: template.textBody,
        });

        logInfo(`Sent meeting cancellation to ${attendee.email}`);
      } catch (error) {
        logError(`Error sending meeting cancellation to ${attendee.email}`, error as Error);
        throw error;
      }
    }
  }

  // Meeting reminder
  async sendMeetingReminder(data: MeetingEmailData): Promise<void> {
    const template = this.createMeetingReminderTemplate(data);
    
    for (const attendee of data.attendees) {
      try {
        await this.transporter.sendMail({
          from: `"${config.bot.displayName}" <${config.email.user}>`,
          to: attendee.email,
          subject: template.subject,
          html: template.htmlBody,
          text: template.textBody,
        });

        logInfo(`Sent meeting reminder to ${attendee.email}`);
      } catch (error) {
        logError(`Error sending meeting reminder to ${attendee.email}`, error as Error);
        throw error;
      }
    }
  }

  // Custom email
  async sendCustomEmail(
    to: string,
    subject: string,
    htmlBody: string,
    textBody?: string
  ): Promise<void> {
    try {
      await this.transporter.sendMail({
        from: `"${config.bot.displayName}" <${config.email.user}>`,
        to,
        subject,
        html: htmlBody,
        text: textBody || this.stripHtml(htmlBody),
      });

      logInfo(`Sent custom email to ${to}`);
    } catch (error) {
      logError(`Error sending custom email to ${to}`, error as Error);
      throw error;
    }
  }

  // Template creation methods
  private createMeetingConfirmationTemplate(data: MeetingEmailData): EmailTemplate {
    const startDate = new Date(data.startTime);
    const endDate = new Date(data.endTime);
    const formattedStart = startDate.toLocaleString();
    const formattedEnd = endDate.toLocaleString();

    const htmlBody = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background-color: #0078d4; color: white; padding: 20px; text-align: center; }
          .content { padding: 20px; background-color: #f9f9f9; }
          .meeting-details { background-color: white; padding: 15px; margin: 15px 0; border-left: 4px solid #0078d4; }
          .button { display: inline-block; padding: 10px 20px; background-color: #0078d4; color: white; text-decoration: none; border-radius: 5px; }
          .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>📅 Meeting Confirmed</h1>
          </div>
          <div class="content">
            <h2>Your meeting has been scheduled successfully!</h2>
            <div class="meeting-details">
              <h3>${data.subject}</h3>
              <p><strong>Date:</strong> ${formattedStart}</p>
              <p><strong>Duration:</strong> ${formattedStart} - ${formattedEnd}</p>
              ${data.location ? `<p><strong>Location:</strong> ${data.location}</p>` : ''}
              <p><strong>Organizer:</strong> ${data.organizer.name}</p>
              ${data.description ? `<p><strong>Description:</strong> ${data.description}</p>` : ''}
            </div>
            ${data.joinUrl ? `<p><a href="${data.joinUrl}" class="button">Join Meeting</a></p>` : ''}
            <p>This meeting was scheduled by ${config.bot.displayName}.</p>
          </div>
          <div class="footer">
            <p>Powered by ${config.bot.displayName}</p>
          </div>
        </div>
      </body>
      </html>
    `;

    const textBody = `
Meeting Confirmed: ${data.subject}

Date: ${formattedStart}
Duration: ${formattedStart} - ${formattedEnd}
${data.location ? `Location: ${data.location}` : ''}
Organizer: ${data.organizer.name}
${data.description ? `Description: ${data.description}` : ''}
${data.joinUrl ? `Join URL: ${data.joinUrl}` : ''}

This meeting was scheduled by ${config.bot.displayName}.
    `;

    return {
      subject: `Meeting Confirmed: ${data.subject}`,
      htmlBody,
      textBody,
    };
  }

  private createMeetingUpdateTemplate(data: MeetingEmailData): EmailTemplate {
    const startDate = new Date(data.startTime);
    const endDate = new Date(data.endTime);
    const formattedStart = startDate.toLocaleString();
    const formattedEnd = endDate.toLocaleString();

    const htmlBody = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background-color: #ff8c00; color: white; padding: 20px; text-align: center; }
          .content { padding: 20px; background-color: #f9f9f9; }
          .meeting-details { background-color: white; padding: 15px; margin: 15px 0; border-left: 4px solid #ff8c00; }
          .button { display: inline-block; padding: 10px 20px; background-color: #ff8c00; color: white; text-decoration: none; border-radius: 5px; }
          .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>🔄 Meeting Updated</h1>
          </div>
          <div class="content">
            <h2>Your meeting has been updated</h2>
            <div class="meeting-details">
              <h3>${data.subject}</h3>
              <p><strong>New Date:</strong> ${formattedStart}</p>
              <p><strong>New Duration:</strong> ${formattedStart} - ${formattedEnd}</p>
              ${data.location ? `<p><strong>Location:</strong> ${data.location}</p>` : ''}
              <p><strong>Organizer:</strong> ${data.organizer.name}</p>
              ${data.description ? `<p><strong>Description:</strong> ${data.description}</p>` : ''}
            </div>
            ${data.joinUrl ? `<p><a href="${data.joinUrl}" class="button">Join Meeting</a></p>` : ''}
            <p>This meeting was updated by ${config.bot.displayName}.</p>
          </div>
          <div class="footer">
            <p>Powered by ${config.bot.displayName}</p>
          </div>
        </div>
      </body>
      </html>
    `;

    const textBody = `
Meeting Updated: ${data.subject}

New Date: ${formattedStart}
New Duration: ${formattedStart} - ${formattedEnd}
${data.location ? `Location: ${data.location}` : ''}
Organizer: ${data.organizer.name}
${data.description ? `Description: ${data.description}` : ''}
${data.joinUrl ? `Join URL: ${data.joinUrl}` : ''}

This meeting was updated by ${config.bot.displayName}.
    `;

    return {
      subject: `Meeting Updated: ${data.subject}`,
      htmlBody,
      textBody,
    };
  }

  private createMeetingCancellationTemplate(data: MeetingEmailData): EmailTemplate {
    const startDate = new Date(data.startTime);
    const formattedStart = startDate.toLocaleString();

    const htmlBody = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background-color: #d13438; color: white; padding: 20px; text-align: center; }
          .content { padding: 20px; background-color: #f9f9f9; }
          .meeting-details { background-color: white; padding: 15px; margin: 15px 0; border-left: 4px solid #d13438; }
          .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>❌ Meeting Cancelled</h1>
          </div>
          <div class="content">
            <h2>Your meeting has been cancelled</h2>
            <div class="meeting-details">
              <h3>${data.subject}</h3>
              <p><strong>Original Date:</strong> ${formattedStart}</p>
              <p><strong>Organizer:</strong> ${data.organizer.name}</p>
            </div>
            <p>This meeting was cancelled by ${config.bot.displayName}.</p>
          </div>
          <div class="footer">
            <p>Powered by ${config.bot.displayName}</p>
          </div>
        </div>
      </body>
      </html>
    `;

    const textBody = `
Meeting Cancelled: ${data.subject}

Original Date: ${formattedStart}
Organizer: ${data.organizer.name}

This meeting was cancelled by ${config.bot.displayName}.
    `;

    return {
      subject: `Meeting Cancelled: ${data.subject}`,
      htmlBody,
      textBody,
    };
  }

  private createMeetingReminderTemplate(data: MeetingEmailData): EmailTemplate {
    const startDate = new Date(data.startTime);
    const endDate = new Date(data.endTime);
    const formattedStart = startDate.toLocaleString();
    const formattedEnd = endDate.toLocaleString();

    const htmlBody = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background-color: #107c10; color: white; padding: 20px; text-align: center; }
          .content { padding: 20px; background-color: #f9f9f9; }
          .meeting-details { background-color: white; padding: 15px; margin: 15px 0; border-left: 4px solid #107c10; }
          .button { display: inline-block; padding: 10px 20px; background-color: #107c10; color: white; text-decoration: none; border-radius: 5px; }
          .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>⏰ Meeting Reminder</h1>
          </div>
          <div class="content">
            <h2>Your meeting starts soon!</h2>
            <div class="meeting-details">
              <h3>${data.subject}</h3>
              <p><strong>Date:</strong> ${formattedStart}</p>
              <p><strong>Duration:</strong> ${formattedStart} - ${formattedEnd}</p>
              ${data.location ? `<p><strong>Location:</strong> ${data.location}</p>` : ''}
              <p><strong>Organizer:</strong> ${data.organizer.name}</p>
              ${data.description ? `<p><strong>Description:</strong> ${data.description}</p>` : ''}
            </div>
            ${data.joinUrl ? `<p><a href="${data.joinUrl}" class="button">Join Meeting</a></p>` : ''}
            <p>This reminder was sent by ${config.bot.displayName}.</p>
          </div>
          <div class="footer">
            <p>Powered by ${config.bot.displayName}</p>
          </div>
        </div>
      </body>
      </html>
    `;

    const textBody = `
Meeting Reminder: ${data.subject}

Date: ${formattedStart}
Duration: ${formattedStart} - ${formattedEnd}
${data.location ? `Location: ${data.location}` : ''}
Organizer: ${data.organizer.name}
${data.description ? `Description: ${data.description}` : ''}
${data.joinUrl ? `Join URL: ${data.joinUrl}` : ''}

This reminder was sent by ${config.bot.displayName}.
    `;

    return {
      subject: `Meeting Reminder: ${data.subject}`,
      htmlBody,
      textBody,
    };
  }

  private stripHtml(html: string): string {
    return html.replace(/<[^>]*>/g, '');
  }
}

// Export singleton instance
export const emailService = new EmailService(); 