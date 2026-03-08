# Email Configuration Guide

To receive OTP codes via email, you need to configure email settings in your `.env` file.

## Quick Setup for Gmail

1. **Create a `.env` file** in the `Project` directory (if it doesn't exist)

2. **Add the following to your `.env` file:**

```env
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
DEFAULT_FROM_EMAIL=your-email@gmail.com
```

3. **For Gmail, you need to generate an App Password:**
   - Go to your Google Account settings
   - Enable 2-Step Verification (if not already enabled)
   - Go to Security → 2-Step Verification → App passwords
   - Generate a new app password for "Mail"
   - Use this 16-character password as `EMAIL_HOST_PASSWORD` (not your regular Gmail password)

## Other Email Providers

### Outlook/Hotmail
```env
EMAIL_HOST=smtp-mail.outlook.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@outlook.com
EMAIL_HOST_PASSWORD=your-password
DEFAULT_FROM_EMAIL=your-email@outlook.com
```

### Yahoo Mail
```env
EMAIL_HOST=smtp.mail.yahoo.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@yahoo.com
EMAIL_HOST_PASSWORD=your-app-password
DEFAULT_FROM_EMAIL=your-email@yahoo.com
```

### Custom SMTP Server
```env
EMAIL_HOST=your-smtp-server.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@domain.com
EMAIL_HOST_PASSWORD=your-password
DEFAULT_FROM_EMAIL=your-email@domain.com
```

## Testing

### Method 1: Test Email Command (Recommended)
Use the built-in test command to verify your email configuration:

```bash
python manage.py test_email your-email@gmail.com
```

This will:
- Show your current email configuration
- Attempt to send a test email
- Display detailed error messages if something is wrong

### Method 2: Test via Forgot Password
After configuring your email settings:
1. **Restart your Django server** (important - settings are loaded at startup)
2. Go to the "Forgot Password" page
3. Enter a registered email address
4. Click "Send OTP"
5. Check your email inbox (and spam folder) for the OTP code

### What to Expect

**If email is configured correctly:**
- You'll see: "OTP has been sent to your email address (your-email@example.com). Please check your inbox and spam folder."
- Check your email for the OTP code

**If email is NOT configured:**
- You'll see a clear error message explaining what's missing
- The error will tell you which environment variables need to be set

## Troubleshooting

- **Email not sending?** Check that all email variables are set correctly in `.env`
- **Gmail authentication error?** Make sure you're using an App Password, not your regular password
- **Connection timeout?** Check your firewall/network settings
- **Still not working?** The system will show an error message with details

## Note

If email credentials are not configured, the system will automatically fall back to console mode (for development only).

