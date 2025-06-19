import dotenv from 'dotenv';
import path from 'path';

// Load environment variables
dotenv.config();

export interface BotConfig {
  microsoft: {
    appId: string;
    appPassword: string;
    tenantId: string;
  };
  graph: {
    clientId: string;
    clientSecret: string;
    tenantId: string;
  };
  bot: {
    name: string;
    displayName: string;
    description: string;
  };
  server: {
    port: number;
    nodeEnv: string;
  };
  database: {
    path: string;
  };
  email: {
    host: string;
    port: number;
    secure: boolean;
    user: string;
    pass: string;
  };
  logging: {
    level: string;
    file: string;
  };
  security: {
    sessionSecret: string;
    encryptionKey: string;
  };
  timezone: {
    default: string;
  };
  rateLimit: {
    windowMs: number;
    maxRequests: number;
  };
  features: {
    emailNotifications: boolean;
    calendarIntegration: boolean;
    teamsIntegration: boolean;
    analytics: boolean;
  };
}

export const config: BotConfig = {
  microsoft: {
    appId: process.env.MICROSOFT_APP_ID || '',
    appPassword: process.env.MICROSOFT_APP_PASSWORD || '',
    tenantId: process.env.MICROSOFT_APP_TENANT_ID || '',
  },
  graph: {
    clientId: process.env.GRAPH_CLIENT_ID || '',
    clientSecret: process.env.GRAPH_CLIENT_SECRET || '',
    tenantId: process.env.GRAPH_TENANT_ID || '',
  },
  bot: {
    name: process.env.BOT_NAME || 'PennyTeams',
    displayName: process.env.BOT_DISPLAY_NAME || 'PennyTeams Assistant',
    description: process.env.BOT_DESCRIPTION || 'Your AI assistant for Teams scheduling and calendar management',
  },
  server: {
    port: parseInt(process.env.PORT || '3978', 10),
    nodeEnv: process.env.NODE_ENV || 'development',
  },
  database: {
    path: process.env.DATABASE_PATH || path.join(process.cwd(), 'data', 'pennyteams.db'),
  },
  email: {
    host: process.env.SMTP_HOST || 'smtp.office365.com',
    port: parseInt(process.env.SMTP_PORT || '587', 10),
    secure: process.env.SMTP_SECURE === 'true',
    user: process.env.SMTP_USER || '',
    pass: process.env.SMTP_PASS || '',
  },
  logging: {
    level: process.env.LOG_LEVEL || 'info',
    file: process.env.LOG_FILE || path.join(process.cwd(), 'logs', 'pennyteams.log'),
  },
  security: {
    sessionSecret: process.env.SESSION_SECRET || 'default-session-secret-change-in-production',
    encryptionKey: process.env.ENCRYPTION_KEY || 'default-encryption-key-change-in-production',
  },
  timezone: {
    default: process.env.DEFAULT_TIMEZONE || 'UTC',
  },
  rateLimit: {
    windowMs: parseInt(process.env.RATE_LIMIT_WINDOW_MS || '900000', 10),
    maxRequests: parseInt(process.env.RATE_LIMIT_MAX_REQUESTS || '100', 10),
  },
  features: {
    emailNotifications: process.env.ENABLE_EMAIL_NOTIFICATIONS === 'true',
    calendarIntegration: process.env.ENABLE_CALENDAR_INTEGRATION === 'true',
    teamsIntegration: process.env.ENABLE_TEAMS_INTEGRATION === 'true',
    analytics: process.env.ENABLE_ANALYTICS === 'true',
  },
};

// Validation function
export function validateConfig(): void {
  const requiredFields = [
    'microsoft.appId',
    'microsoft.appPassword',
    'graph.clientId',
    'graph.clientSecret',
  ];

  for (const field of requiredFields) {
    const value = field.split('.').reduce((obj, key) => obj?.[key], config);
    if (!value) {
      throw new Error(`Missing required configuration: ${field}`);
    }
  }
} 