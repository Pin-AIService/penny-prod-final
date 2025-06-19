#!/usr/bin/env node

const fs = require('fs');
const path = require('path');
const readline = require('readline');

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout
});

console.log('🚫 NO MICROSOFT - PennyTeams Simple Setup');
console.log('==========================================\n');
console.log('This setup uses ZERO Microsoft services!');
console.log('No credit cards, no registrations, no bullshit!\n');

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

    console.log('Let\'s set up your local scheduling assistant!\n');

    // Email Configuration
    console.log('📧 Email Configuration (Choose your free email service):');
    console.log('1. Gmail (free)');
    console.log('2. ProtonMail (free)');
    console.log('3. Local SMTP (free)');
    console.log('4. Other (custom)');
    
    const emailChoice = await question('Choose email service (1-4): ');
    
    let smtpHost, smtpPort, smtpUser, smtpPass;
    
    switch(emailChoice) {
      case '1': // Gmail
        smtpHost = 'smtp.gmail.com';
        smtpPort = '587';
        smtpUser = await question('Gmail address: ');
        console.log('Note: You\'ll need to create an App Password in your Google Account settings');
        smtpPass = await question('Gmail App Password: ');
        break;
        
      case '2': // ProtonMail
        smtpHost = '127.0.0.1';
        smtpPort = '1025';
        smtpUser = await question('ProtonMail address: ');
        smtpPass = await question('ProtonMail password: ');
        break;
        
      case '3': // Local SMTP
        smtpHost = 'localhost';
        smtpPort = '1025';
        smtpUser = 'local';
        smtpPass = 'local';
        console.log('✅ Using local SMTP (no external email needed)');
        break;
        
      case '4': // Custom
        smtpHost = await question('SMTP Host: ');
        smtpPort = await question('SMTP Port: ');
        smtpUser = await question('SMTP User: ');
        smtpPass = await question('SMTP Password: ');
        break;
        
      default:
        console.log('Invalid choice, using local SMTP');
        smtpHost = 'localhost';
        smtpPort = '1025';
        smtpUser = 'local';
        smtpPass = 'local';
    }

    // Bot Configuration
    console.log('\n🤖 Bot Configuration:');
    const botName = await question('Bot Name (default: PennyTeams): ') || 'PennyTeams';
    const botDisplayName = await question('Bot Display Name (default: Local Scheduler): ') || 'Local Scheduler';
    const port = await question('Port (default: 3978): ') || '3978';

    // Security Configuration
    console.log('\n🔒 Security Configuration:');
    const sessionSecret = require('crypto').randomBytes(32).toString('hex');
    const encryptionKey = require('crypto').randomBytes(32).toString('hex');
    console.log('✅ Auto-generated secure keys');

    // Generate .env content
    const envContent = `# PennyTeams Simple Configuration (NO MICROSOFT!)

# Bot Configuration
BOT_NAME=${botName}
BOT_DISPLAY_NAME=${botDisplayName}
BOT_DESCRIPTION=Local scheduling assistant (no Microsoft required)

# Server Configuration
PORT=${port}
NODE_ENV=development

# Database Configuration
DATABASE_PATH=./data/pennyteams.db

# Email Configuration (FREE SERVICE)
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

# Feature Flags (NO MICROSOFT SERVICES)
ENABLE_EMAIL_NOTIFICATIONS=true
ENABLE_CALENDAR_INTEGRATION=false
ENABLE_TEAMS_INTEGRATION=false
ENABLE_ANALYTICS=false
ENABLE_LOCAL_MODE=true

# Local Mode Configuration
LOCAL_CALENDAR_PATH=./data/calendar.json
LOCAL_NOTIFICATIONS=true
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

    // Create sample calendar file
    const calendarPath = path.join(process.cwd(), 'data', 'calendar.json');
    if (!fs.existsSync(calendarPath)) {
      const sampleCalendar = {
        meetings: [],
        lastUpdated: new Date().toISOString()
      };
      fs.writeFileSync(calendarPath, JSON.stringify(sampleCalendar, null, 2));
      console.log('✅ Created sample calendar file');
    }

    console.log('\n🎉 Setup completed successfully!');
    console.log('\n📋 What you get:');
    console.log('✅ Local scheduling assistant');
    console.log('✅ Web interface at http://localhost:' + port);
    console.log('✅ Email notifications (via your chosen service)');
    console.log('✅ Local data storage (no cloud)');
    console.log('✅ NO Microsoft dependencies');
    console.log('✅ NO credit cards required');
    console.log('✅ NO registrations needed');
    
    console.log('\n🚀 Next steps:');
    console.log('1. Install dependencies: npm install');
    console.log('2. Build the application: npm run build');
    console.log('3. Start the bot: npm start');
    console.log('4. Open http://localhost:' + port + ' in your browser');
    console.log('\n📚 For more information, see SIMPLE_SETUP.md');

  } catch (error) {
    console.error('❌ Setup failed:', error.message);
  } finally {
    rl.close();
  }
}

setup(); 