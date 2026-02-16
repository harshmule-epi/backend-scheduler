"""
Email Service Utility
Handles sending emails for password reset and other notifications
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from config.settings import settings

logger = logging.getLogger(__name__)


class EmailService:
    """Service for sending emails"""
    
    def __init__(self):
        self.smtp_host = settings.SMTP_HOST
        self.smtp_port = settings.SMTP_PORT
        self.smtp_username = settings.SMTP_USERNAME
        self.smtp_password = settings.SMTP_PASSWORD
        self.smtp_use_tls = settings.SMTP_USE_TLS
        self.from_email = settings.SMTP_FROM_EMAIL
        self.from_name = settings.SMTP_FROM_NAME
        self.frontend_url = settings.FRONTEND_URL
        
        # Validate email configuration on initialization
        self._validate_config()
    
    def _validate_config(self):
        """Validate email configuration and log warnings if misconfigured"""
        if not self.smtp_username or not self.smtp_password:
            logger.warning(
                "SMTP credentials not configured. Email sending will fail. "
                "Please set SMTP_USERNAME and SMTP_PASSWORD in your environment variables or .env file. "
                "For Gmail, you need to use an App Password, not your regular password. "
                "See: https://support.google.com/accounts/answer/185833"
            )
        if not self.smtp_host:
            logger.warning("SMTP_HOST not configured. Email sending will fail.")
        if not self.from_email or self.from_email == "noreply@example.com":
            logger.warning("SMTP_FROM_EMAIL not configured or using default value.")
    
    def send_password_reset_email(
        self,
        to_email: str,
        reset_token: str,
        user_name: Optional[str] = None,
        username: Optional[str] = None,
        tenant_name: Optional[str] = None
    ) -> bool:
        """
        Send password reset email to user.
        
        Args:
            to_email: Recipient email address
            reset_token: Password reset token
            user_name: Optional user full name (first_name last_name) for personalization
            username: Optional username for personalization
            tenant_name: Optional tenant name
            
        Returns:
            True if email sent successfully, False otherwise
        """
        try:
            # Build reset URL
            reset_url = f"{self.frontend_url}?token={reset_token}"
            
            # Create email content
            subject = "Password Reset Request"
            
            # HTML email body
            html_body = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        line-height: 1.6;
                        color: #333;
                    }}
                    .container {{
                        max-width: 600px;
                        margin: 0 auto;
                        padding: 20px;
                    }}
                    .header {{
                        background-color: #4CAF50;
                        color: white;
                        padding: 20px;
                        text-align: center;
                        border-radius: 5px 5px 0 0;
                    }}
                    .content {{
                        background-color: #f9f9f9;
                        padding: 30px;
                        border-radius: 0 0 5px 5px;
                    }}
                    .button {{
                        display: inline-block;
                        padding: 12px 30px;
                        background-color: #4CAF50;
                        color: white;
                        text-decoration: none;
                        border-radius: 5px;
                        margin: 20px 0;
                    }}
                    .footer {{
                        margin-top: 20px;
                        padding-top: 20px;
                        border-top: 1px solid #ddd;
                        font-size: 12px;
                        color: #666;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>Password Reset Request</h1>
                    </div>
                    <div class="content">
                        <p>Hello{f' {user_name}' if user_name else (f' {username}' if username else '')},</p>
                        <p>We received a request to reset your password for your{f' {tenant_name}' if tenant_name else ''} account{f' (username: {username})' if username else ''}.</p>
                        <p>Click the button below to reset your password:</p>
                        <p style="text-align: center;">
                            <a href="{reset_url}" class="button">Reset Password</a>
                        </p>
                        <p>Or copy and paste this link into your browser:</p>
                        <p style="word-break: break-all; color: #666;">{reset_url}</p>
                        <p><strong>This link will expire in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes.</strong></p>
                        <p>If you didn't request a password reset, please ignore this email. Your password will remain unchanged.</p>
                    </div>
                    <div class="footer">
                        <p>This is an automated message. Please do not reply to this email.</p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Plain text email body
            text_body = f"""
            Password Reset Request
            
            Hello{f' {user_name}' if user_name else (f' {username}' if username else '')},
            
            We received a request to reset your password for your{f' {tenant_name}' if tenant_name else ''} account{f' (username: {username})' if username else ''}.
            
            Click the following link to reset your password:
            {reset_url}
            
            This link will expire in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes.
            
            If you didn't request a password reset, please ignore this email. Your password will remain unchanged.
            
            This is an automated message. Please do not reply to this email.
            """
            
            return self._send_email(
                to_email=to_email,
                subject=subject,
                html_body=html_body,
                text_body=text_body
            )
            
        except Exception as e:
            logger.error(f"Failed to send password reset email to {to_email}: {str(e)}")
            return False
    
    def _send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str
    ) -> bool:
        """
        Send email using SMTP.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            html_body: HTML email body
            text_body: Plain text email body
            
        Returns:
            True if email sent successfully, False otherwise
        """
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.from_name} <{self.from_email}>"
            msg['To'] = to_email
            
            # Attach both plain text and HTML versions
            part1 = MIMEText(text_body, 'plain')
            part2 = MIMEText(html_body, 'html')
            
            msg.attach(part1)
            msg.attach(part2)
            
            # Check if credentials are configured
            if not self.smtp_username or not self.smtp_password:
                logger.error(
                    f"Cannot send email to {to_email}: SMTP credentials not configured. "
                    "Please set SMTP_USERNAME and SMTP_PASSWORD environment variables. "
                    "For Gmail, use an App Password: https://support.google.com/accounts/answer/185833"
                )
                return False
            
            # Connect to SMTP server and send
            try:
                if self.smtp_use_tls:
                    server = smtplib.SMTP(self.smtp_host, self.smtp_port)
                    server.starttls()
                else:
                    server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port)
                
                # Authenticate with SMTP server
                server.login(self.smtp_username, self.smtp_password)
                
                # Send email
                server.send_message(msg)
                server.quit()
                
                logger.info(f"Password reset email sent successfully to {to_email}")
                return True
                
            except smtplib.SMTPAuthenticationError as e:
                error_msg = str(e)
                logger.error(
                    f"SMTP Authentication failed for {to_email}: {error_msg}\n"
                    "Common causes:\n"
                    "1. Incorrect SMTP_USERNAME or SMTP_PASSWORD\n"
                    "2. For Gmail: You must use an App Password, not your regular password\n"
                    "   - Enable 2-Step Verification: https://myaccount.google.com/security\n"
                    "   - Generate App Password: https://myaccount.google.com/apppasswords\n"
                    "3. 'Less secure app access' may need to be enabled (not recommended)\n"
                    "4. Check if your email provider requires different SMTP settings"
                )
                return False
            except smtplib.SMTPException as e:
                error_code = getattr(e, 'smtp_code', None)
                error_msg = str(e)
                logger.error(
                    f"SMTP error sending email to {to_email} (Code: {error_code}): {error_msg}\n"
                    f"SMTP Server: {self.smtp_host}:{self.smtp_port}\n"
                    f"Using TLS: {self.smtp_use_tls}"
                )
                return False
                
        except Exception as e:
            logger.error(f"Unexpected error sending email to {to_email}: {str(e)}", exc_info=True)
            return False


# Global email service instance
email_service = EmailService()

