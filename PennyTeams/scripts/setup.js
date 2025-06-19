#!/usr/bin/env node

const fs = require('fs');
const path = require('path');
const readline = require('readline');

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout
});

console.log('🚀 PennyTeams Bot Setup Wizard');
console.log('===============================\n');

async function question(prompt) {
  return new Promise((resolve) => {
    rl.question(prompt, resolve);
  });
}

async function setup() {
  try {
    // Check if .env already exists
    const envPath = path.join(process.cwd(), '.env');
    if (fs.existsSync(envPath)) {
      const overwrite = await question('.env file already exists. Overwrite? (y/N): ');
      if (overwrite.toLowerCase() !== 'y') {
        console.log('Setup cancelled.');
        rl.close();
        return;
      }
    }

    console.log('Please provide the following configuration details:\n');

    // Bot Framework Configuration
    console.log('📋 Bot Framework Configuration:');
    const microsoftAppId = await question('Microsoft App ID: ');
    const microsoftAppPassword = await question('Microsoft App Password: ');
    const microsoftAppTenantId = await question('Microsoft App Tenant ID: ');

    // Graph API Configuration
    console.log('\n📊 Microsoft Graph API Configuration:');
    const graphClientId = await question('Graph Client ID: ');
    const graphClientSecret = await question('Graph Client Secret: ');
    const graphTenantId = await question('Graph Tenant ID: ');

    // Bot Configuration
    console.log('\n🤖 Bot Configuration:');
    const botName = await question('Bot Name (default: PennyTeams): ') || 'PennyTeams';
    const botDisplayName = await question('Bot Display Name (default: PennyTeams Assistant): ') || 'PennyTeams Assistant';
    const botDescription = await question('Bot Description (default: Your AI assistant for Teams scheduling): ') || 'Your AI assistant for Teams scheduling and calendar management';

    // Server Configuration
    console.log('\n🌐 Server Configuration:');
    const port = await question('Port (default: 3978): ') || '3978';
    const nodeEnv = await question('Environment (default: development): ') || 'development';

    // Email Configuration
    console.log('\n📧 Email Configuration:');
    const smtpHost = await question('SMTP Host (default: smtp.office365.com): ') || 'smtp.office365.com';
    const smtpPort = await question('SMTP Port (default: 587): ') || '587';
    const smtpUser = await question('SMTP User (email): ');
    const smtpPass = await question('SMTP Password: ');

    // Security Configuration
    console.log('\n🔒 Security Configuration:');
    const sessionSecret = await question('Session Secret (default: auto-generated): ') || require('crypto').randomBytes(32).toString('hex');
    const encryptionKey = await question('Encryption Key (default: auto-generated): ') || require('crypto').randomBytes(32).toString('hex');

    // Generate .env content
    const envContent = `# PennyTeams Bot Configuration

# Bot Framework Configuration
MICROSOFT_APP_ID=${microsoftAppId}
MICROSOFT_APP_PASSWORD=${microsoftAppPassword}
MICROSOFT_APP_TENANT_ID=${microsoftAppTenantId}

# Microsoft Graph API Configuration
GRAPH_CLIENT_ID=${graphClientId}
GRAPH_CLIENT_SECRET=${graphClientSecret}
GRAPH_TENANT_ID=${graphTenantId}

# Bot Configuration
BOT_NAME=${botName}
BOT_DISPLAY_NAME=${botDisplayName}
BOT_DESCRIPTION=${botDescription}

# Server Configuration
PORT=${port}
NODE_ENV=${nodeEnv}

# Database Configuration
DATABASE_PATH=./data/pennyteams.db

# Email Configuration
SMTP_HOST=${smtpHost}
SMTP_PORT=${smtpPort}
SMTP_SECURE=false
SMTP_USER=${smtpUser}
SMTP_PASS=${smtpPass}

# Logging Configuration
LOG_LEVEL=info
LOG_FILE=./logs/pennyteams.log

# Security Configuration
SESSION_SECRET=${sessionSecret}
ENCRYPTION_KEY=${encryptionKey}

# Time Zone Configuration
DEFAULT_TIMEZONE=UTC

# Rate Limiting
RATE_LIMIT_WINDOW_MS=900000
RATE_LIMIT_MAX_REQUESTS=100

# Feature Flags
ENABLE_EMAIL_NOTIFICATIONS=true
ENABLE_CALENDAR_INTEGRATION=true
ENABLE_TEAMS_INTEGRATION=true
ENABLE_ANALYTICS=false
`;

    // Write .env file
    fs.writeFileSync(envPath, envContent);

    // Create necessary directories
    const dirs = ['data', 'logs'];
    dirs.forEach(dir => {
      const dirPath = path.join(process.cwd(), dir);
      if (!fs.existsSync(dirPath)) {
        fs.mkdirSync(dirPath, { recursive: true });
        console.log(`✅ Created directory: ${dir}`);
      }
    });

    console.log('\n✅ Setup completed successfully!');
    console.log('\n📋 Next steps:');
    console.log('1. Review the generated .env file');
    console.log('2. Install dependencies: npm install');
    console.log('3. Build the application: npm run build');
    console.log('4. Start the bot: npm start');
    console.log('\n📚 For more information, see README.md');

  } catch (error) {
    console.error('❌ Setup failed:', error.message);
  } finally {
    rl.close();
  }
}

setup(); 