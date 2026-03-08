"""
Management command to test email configuration
Usage: python manage.py test_email recipient@example.com
"""
from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.conf import settings
import sys


class Command(BaseCommand):
    help = 'Test email configuration by sending a test email'

    def add_arguments(self, parser):
        parser.add_argument('recipient', type=str, help='Email address to send test email to')

    def handle(self, *args, **options):
        recipient = options['recipient']
        
        # Check email configuration
        self.stdout.write("\n" + "="*60)
        self.stdout.write("Email Configuration Test")
        self.stdout.write("="*60)
        
        email_backend = getattr(settings, 'EMAIL_BACKEND', 'Not set')
        email_host = getattr(settings, 'EMAIL_HOST', 'Not set')
        email_port = getattr(settings, 'EMAIL_PORT', 'Not set')
        email_host_user = getattr(settings, 'EMAIL_HOST_USER', 'Not set')
        email_host_password = '***' if getattr(settings, 'EMAIL_HOST_PASSWORD', '') else 'Not set'
        default_from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'Not set')
        
        self.stdout.write(f"EMAIL_BACKEND: {email_backend}")
        self.stdout.write(f"EMAIL_HOST: {email_host}")
        self.stdout.write(f"EMAIL_PORT: {email_port}")
        self.stdout.write(f"EMAIL_HOST_USER: {email_host_user}")
        self.stdout.write(f"EMAIL_HOST_PASSWORD: {email_host_password}")
        self.stdout.write(f"DEFAULT_FROM_EMAIL: {default_from_email}")
        self.stdout.write("="*60 + "\n")
        
        # Check if email is configured
        if 'console' in email_backend.lower():
            self.stdout.write(self.style.ERROR(
                "ERROR: Email is configured to use console backend.\n"
                "Please set EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in your .env file."
            ))
            sys.exit(1)
        
        if not email_host_user or email_host_user == 'Not set':
            self.stdout.write(self.style.ERROR(
                "ERROR: EMAIL_HOST_USER is not set.\n"
                "Please add EMAIL_HOST_USER to your .env file."
            ))
            sys.exit(1)
        
        if not getattr(settings, 'EMAIL_HOST_PASSWORD', ''):
            self.stdout.write(self.style.ERROR(
                "ERROR: EMAIL_HOST_PASSWORD is not set.\n"
                "Please add EMAIL_HOST_PASSWORD to your .env file."
            ))
            sys.exit(1)
        
        # Try to send test email
        self.stdout.write(f"Attempting to send test email to: {recipient}")
        try:
            result = send_mail(
                'Test Email - HMS',
                'This is a test email from your HMS application.\n\nIf you received this, your email configuration is working correctly!',
                default_from_email,
                [recipient],
                fail_silently=False,
            )
            self.stdout.write(self.style.SUCCESS(
                f"\n✓ SUCCESS! Test email sent successfully to {recipient}\n"
                f"Result: {result} email(s) sent"
            ))
            self.stdout.write("\nPlease check the recipient's inbox (and spam folder).")
        except Exception as e:
            self.stdout.write(self.style.ERROR(
                f"\n✗ FAILED to send email!\n"
                f"Error: {str(e)}\n"
            ))
            self.stdout.write("\nTroubleshooting:")
            self.stdout.write("1. Check that EMAIL_HOST_USER and EMAIL_HOST_PASSWORD are correct")
            self.stdout.write("2. For Gmail: Use an App Password (not your regular password)")
            self.stdout.write("3. Make sure 2-Step Verification is enabled for Gmail")
            self.stdout.write("4. Check your internet connection and firewall settings")
            sys.exit(1)

