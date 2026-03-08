# Quick Setup Guide - Create .env File

## Step 1: Create the .env file

1. Navigate to the `Project` folder in your file explorer
2. Create a new file named `.env` (with the dot at the beginning)
   - In Windows: Right-click → New → Text Document → Rename to `.env`
   - Make sure the file extension is `.env` (not `.env.txt`)

## Step 2: Add Email Configuration

Open the `.env` file in a text editor and add the following:

```env
# Django Settings
DJANGO_SECRET_KEY=dev-secret-key-change-in-production
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

# Email Configuration (Required for OTP functionality)
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password-here
DEFAULT_FROM_EMAIL=your-email@gmail.com
```

## Step 3: Replace with Your Gmail Credentials

### For Gmail Users:

1. **Get your Gmail App Password:**
   - Go to: https://myaccount.google.com/security
   - Enable **2-Step Verification** (if not already enabled)
   - Go to: https://myaccount.google.com/apppasswords
   - Click "Select app" → Choose "Mail"
   - Click "Select device" → Choose "Other (Custom name)" → Type "HMS"
   - Click "Generate"
   - Copy the 16-character password (it looks like: `abcd efgh ijkl mnop`)

2. **Update your .env file:**
   - Replace `your-email@gmail.com` with your actual Gmail address
   - Replace `your-app-password-here` with the 16-character app password (remove spaces)
   - Replace `DEFAULT_FROM_EMAIL` with your Gmail address

### Example (with real values):
```env
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=narayanan1217@gmail.com
EMAIL_HOST_PASSWORD=abcdefghijklmnop
DEFAULT_FROM_EMAIL=narayanan1217@gmail.com
```

## Step 4: Save and Restart

1. **Save** the `.env` file
2. **Restart your Django server** (stop it with CTRL+C and start again with `python manage.py runserver`)
3. The warning should disappear and email will work!

## Step 5: Test Email Configuration

Test your email setup:
```bash
python manage.py test_email your-email@gmail.com
```

Or test via the "Forgot Password" page in your browser.

## Troubleshooting

- **File not found?** Make sure the `.env` file is in the `Project` folder (same folder as `manage.py`)
- **Still showing warning?** Make sure you restarted the Django server after creating/editing `.env`
- **Gmail authentication error?** Make sure you're using an App Password, not your regular Gmail password
- **Can't find App Passwords?** Make sure 2-Step Verification is enabled first

