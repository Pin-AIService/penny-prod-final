# 🆓 PennyTeams - FREE Setup Guide (No Credit Card Required)

This guide will help you set up PennyTeams completely free using only free services and your existing Microsoft account.

## ✅ What You Need (All Free)

1. **Microsoft Account** (personal, work, or school - any existing one)
2. **GitHub Account** (free)
3. **Local Computer** or **Free Cloud Hosting**

## 🚀 Option 1: Local Development (Recommended)

### Step 1: Install Dependencies
```bash
# Make sure you have Node.js installed (free download from nodejs.org)
npm install
```

### Step 2: Quick Setup
```bash
# Run the setup wizard
node scripts/setup.js
```

### Step 3: Get Free Azure Resources

#### A. Create Free Azure Account
1. Go to [Azure Portal](https://portal.azure.com)
2. Click "Start free" (no credit card required for free tier)
3. Use your existing Microsoft account

#### B. Create Bot Registration (Free)
1. In Azure Portal, search for "Bot Channels Registration"
2. Click "Create"
3. Choose "Free" pricing tier
4. Fill in basic details
5. **Save the App ID and Password**

#### C. Create App Registration (Free)
1. Go to "App Registrations" in Azure Portal
2. Click "New registration"
3. Name it "PennyTeams-Graph"
4. **Save the Application ID**
5. Go to "Certificates & secrets"
6. Create a new client secret
7. **Save the Client Secret**

### Step 4: Configure Environment
```bash
# Edit your .env file with the free credentials
nano .env
```

Add your free credentials:
```env
MICROSOFT_APP_ID=your-free-bot-app-id
MICROSOFT_APP_PASSWORD=your-free-bot-password
MICROSOFT_APP_TENANT_ID=your-tenant-id

GRAPH_CLIENT_ID=your-free-graph-client-id
GRAPH_CLIENT_SECRET=your-free-graph-client-secret
GRAPH_TENANT_ID=your-tenant-id

# Use your existing email
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USER=your-existing-email@outlook.com
SMTP_PASS=your-existing-email-password
```

### Step 5: Run Locally
```bash
npm run build
npm start
```

## 🌐 Option 2: Free Cloud Hosting

### Railway (Free Tier)
1. Go to [Railway.app](https://railway.app)
2. Sign up with GitHub (free)
3. Connect your PennyTeams repository
4. Add environment variables
5. Deploy (free tier available)

### Render (Free Tier)
1. Go to [Render.com](https://render.com)
2. Sign up with GitHub (free)
3. Create a new Web Service
4. Connect your repository
5. Add environment variables
6. Deploy (free tier available)

### GitHub Codespaces (Free)
1. Open your repository on GitHub
2. Click "Code" → "Codespaces"
3. Create new codespace
4. Run setup in the cloud (free)

## 🔧 Free Development Tools

### ngrok (Free for Local Testing)
```bash
# Install ngrok (free)
npm install -g ngrok

# Expose your local bot
ngrok http 3978

# Use the ngrok URL as your messaging endpoint
# Example: https://abc123.ngrok.io/api/messages
```

### Visual Studio Code (Free)
- Download from [code.visualstudio.com](https://code.visualstudio.com)
- Install extensions for TypeScript and Node.js

## 📱 Free Microsoft Services

### Microsoft 365 (Free Tier)
- Use your existing Microsoft account
- No additional subscription needed
- Free tier includes:
  - Outlook email
  - Teams (limited)
  - OneDrive (5GB)

### Microsoft Graph API (Free)
- Free for basic usage
- No credit card required
- Sufficient for bot functionality

## 🎯 What You Get (Completely Free)

✅ **Full Bot Functionality**
- Schedule meetings
- Check availability
- Send email notifications
- Teams integration

✅ **Local Development**
- Run on your computer
- No hosting costs
- Full control

✅ **Free Cloud Options**
- Multiple free hosting providers
- No credit card required
- Scalable when needed

## 🚨 Important Notes

1. **No Credit Card Required**: All services used have free tiers
2. **Your Data**: Stored locally or on free cloud services
3. **No Monthly Costs**: Everything is free forever
4. **Upgrade Later**: Can always upgrade to paid services if needed

## 🆘 Need Help?

If you encounter any issues:
1. Check the troubleshooting section in README.md
2. Use free community support (GitHub Issues, Stack Overflow)
3. All tools and services mentioned are free and well-documented

## 🎉 You're Ready!

After following this guide, you'll have a fully functional PennyTeams bot running completely free with no credit card required! 