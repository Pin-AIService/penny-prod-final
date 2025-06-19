import sqlite3 from 'sqlite3';
import path from 'path';
import { config } from '../config';
import { logInfo, logError } from '../utils/logger';

export class DatabaseService {
  private db: sqlite3.Database;

  constructor() {
    // Ensure data directory exists
    const dataDir = path.dirname(config.database.path);
    const fs = require('fs');
    if (!fs.existsSync(dataDir)) {
      fs.mkdirSync(dataDir, { recursive: true });
    }

    this.db = new sqlite3.Database(config.database.path, (err) => {
      if (err) {
        logError('Error opening database', err);
        throw err;
      }
      logInfo('Connected to SQLite database');
      this.initializeTables();
    });
  }

  private initializeTables(): void {
    const createTables = `
      -- User sessions table
      CREATE TABLE IF NOT EXISTS user_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        conversation_id TEXT NOT NULL,
        session_data TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, conversation_id)
      );

      -- Meeting data table
      CREATE TABLE IF NOT EXISTS meetings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        meeting_id TEXT UNIQUE NOT NULL,
        organizer_id TEXT NOT NULL,
        subject TEXT NOT NULL,
        start_time DATETIME NOT NULL,
        end_time DATETIME NOT NULL,
        location TEXT,
        attendees TEXT,
        description TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
      );

      -- Bot state table
      CREATE TABLE IF NOT EXISTS bot_state (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id TEXT UNIQUE NOT NULL,
        state_data TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
      );

      -- User preferences table
      CREATE TABLE IF NOT EXISTS user_preferences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT UNIQUE NOT NULL,
        timezone TEXT DEFAULT 'UTC',
        working_hours_start TEXT DEFAULT '09:00',
        working_hours_end TEXT DEFAULT '17:00',
        email_notifications BOOLEAN DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
      );

      -- Audit log table
      CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        action TEXT NOT NULL,
        details TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
      );

      -- Create indexes for better performance
      CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);
      CREATE INDEX IF NOT EXISTS idx_user_sessions_conversation_id ON user_sessions(conversation_id);
      CREATE INDEX IF NOT EXISTS idx_meetings_organizer_id ON meetings(organizer_id);
      CREATE INDEX IF NOT EXISTS idx_meetings_start_time ON meetings(start_time);
      CREATE INDEX IF NOT EXISTS idx_bot_state_conversation_id ON bot_state(conversation_id);
      CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON audit_log(user_id);
      CREATE INDEX IF NOT EXISTS idx_audit_log_timestamp ON audit_log(timestamp);
    `;

    this.db.exec(createTables, (err) => {
      if (err) {
        logError('Error creating tables', err);
      } else {
        logInfo('Database tables initialized successfully');
      }
    });
  }

  // User Sessions
  async saveUserSession(userId: string, conversationId: string, sessionData: any): Promise<void> {
    return new Promise((resolve, reject) => {
      const sql = `
        INSERT OR REPLACE INTO user_sessions (user_id, conversation_id, session_data, updated_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
      `;
      this.db.run(sql, [userId, conversationId, JSON.stringify(sessionData)], (err) => {
        if (err) {
          logError('Error saving user session', err);
          reject(err);
        } else {
          resolve();
        }
      });
    });
  }

  async getUserSession(userId: string, conversationId: string): Promise<any> {
    return new Promise((resolve, reject) => {
      const sql = 'SELECT session_data FROM user_sessions WHERE user_id = ? AND conversation_id = ?';
      this.db.get(sql, [userId, conversationId], (err, row) => {
        if (err) {
          logError('Error getting user session', err);
          reject(err);
        } else {
          resolve(row ? JSON.parse(row.session_data) : null);
        }
      });
    });
  }

  // Meeting Data
  async saveMeeting(meetingData: {
    meetingId: string;
    organizerId: string;
    subject: string;
    startTime: string;
    endTime: string;
    location?: string;
    attendees?: string[];
    description?: string;
  }): Promise<void> {
    return new Promise((resolve, reject) => {
      const sql = `
        INSERT OR REPLACE INTO meetings 
        (meeting_id, organizer_id, subject, start_time, end_time, location, attendees, description, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
      `;
      this.db.run(sql, [
        meetingData.meetingId,
        meetingData.organizerId,
        meetingData.subject,
        meetingData.startTime,
        meetingData.endTime,
        meetingData.location,
        meetingData.attendees ? JSON.stringify(meetingData.attendees) : null,
        meetingData.description,
      ], (err) => {
        if (err) {
          logError('Error saving meeting', err);
          reject(err);
        } else {
          resolve();
        }
      });
    });
  }

  async getMeetingsByOrganizer(organizerId: string, startDate?: string, endDate?: string): Promise<any[]> {
    return new Promise((resolve, reject) => {
      let sql = 'SELECT * FROM meetings WHERE organizer_id = ?';
      const params: any[] = [organizerId];

      if (startDate && endDate) {
        sql += ' AND start_time BETWEEN ? AND ?';
        params.push(startDate, endDate);
      }

      sql += ' ORDER BY start_time DESC';

      this.db.all(sql, params, (err, rows) => {
        if (err) {
          logError('Error getting meetings by organizer', err);
          reject(err);
        } else {
          resolve(rows.map(row => ({
            ...row,
            attendees: row.attendees ? JSON.parse(row.attendees) : []
          })));
        }
      });
    });
  }

  // Bot State
  async saveBotState(conversationId: string, stateData: any): Promise<void> {
    return new Promise((resolve, reject) => {
      const sql = `
        INSERT OR REPLACE INTO bot_state (conversation_id, state_data, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
      `;
      this.db.run(sql, [conversationId, JSON.stringify(stateData)], (err) => {
        if (err) {
          logError('Error saving bot state', err);
          reject(err);
        } else {
          resolve();
        }
      });
    });
  }

  async getBotState(conversationId: string): Promise<any> {
    return new Promise((resolve, reject) => {
      const sql = 'SELECT state_data FROM bot_state WHERE conversation_id = ?';
      this.db.get(sql, [conversationId], (err, row) => {
        if (err) {
          logError('Error getting bot state', err);
          reject(err);
        } else {
          resolve(row ? JSON.parse(row.state_data) : null);
        }
      });
    });
  }

  // User Preferences
  async saveUserPreferences(userId: string, preferences: {
    timezone?: string;
    workingHoursStart?: string;
    workingHoursEnd?: string;
    emailNotifications?: boolean;
  }): Promise<void> {
    return new Promise((resolve, reject) => {
      const sql = `
        INSERT OR REPLACE INTO user_preferences 
        (user_id, timezone, working_hours_start, working_hours_end, email_notifications, updated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
      `;
      this.db.run(sql, [
        userId,
        preferences.timezone || 'UTC',
        preferences.workingHoursStart || '09:00',
        preferences.workingHoursEnd || '17:00',
        preferences.emailNotifications !== false ? 1 : 0,
      ], (err) => {
        if (err) {
          logError('Error saving user preferences', err);
          reject(err);
        } else {
          resolve();
        }
      });
    });
  }

  async getUserPreferences(userId: string): Promise<any> {
    return new Promise((resolve, reject) => {
      const sql = 'SELECT * FROM user_preferences WHERE user_id = ?';
      this.db.get(sql, [userId], (err, row) => {
        if (err) {
          logError('Error getting user preferences', err);
          reject(err);
        } else {
          resolve(row);
        }
      });
    });
  }

  // Audit Log
  async logAuditEvent(userId: string | null, action: string, details?: any): Promise<void> {
    return new Promise((resolve, reject) => {
      const sql = 'INSERT INTO audit_log (user_id, action, details) VALUES (?, ?, ?)';
      this.db.run(sql, [userId, action, details ? JSON.stringify(details) : null], (err) => {
        if (err) {
          logError('Error logging audit event', err);
          reject(err);
        } else {
          resolve();
        }
      });
    });
  }

  // Cleanup old data
  async cleanupOldData(daysToKeep: number = 30): Promise<void> {
    return new Promise((resolve, reject) => {
      const cutoffDate = new Date();
      cutoffDate.setDate(cutoffDate.getDate() - daysToKeep);
      const cutoffString = cutoffDate.toISOString();

      const cleanupQueries = [
        'DELETE FROM user_sessions WHERE updated_at < ?',
        'DELETE FROM bot_state WHERE updated_at < ?',
        'DELETE FROM audit_log WHERE timestamp < ?'
      ];

      let completed = 0;
      const total = cleanupQueries.length;

      cleanupQueries.forEach(query => {
        this.db.run(query, [cutoffString], (err) => {
          if (err) {
            logError('Error during cleanup', err);
          }
          completed++;
          if (completed === total) {
            resolve();
          }
        });
      });
    });
  }

  // Close database connection
  close(): void {
    this.db.close((err) => {
      if (err) {
        logError('Error closing database', err);
      } else {
        logInfo('Database connection closed');
      }
    });
  }
}

// Export singleton instance
export const databaseService = new DatabaseService(); 