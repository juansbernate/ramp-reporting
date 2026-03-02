"""
Email Notifier

Sends email notifications for Ramp expense reports via Gmail SMTP.
Supports HTML formatting and attachment links.

Usage:
    from email_notifier import EmailNotifier

    notifier = EmailNotifier()
    notifier.send_weekly_report_notification(
        recipient_email="manager@company.com",
        recipient_name="John Manager",
        report_url="https://docs.google.com/spreadsheets/d/...",
        metrics_summary={
            'week_range': 'Feb 3-9, 2026',
            'total_spending': 5432.18,
            'transaction_count': 47,
            'wow_change_pct': 10.4
        }
    )
"""

import os
import sys
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class EmailNotifier:
    """Handles email notifications via SMTP (Gmail)"""

    def __init__(self):
        """Initialize email notifier with SMTP configuration from .env"""
        self.smtp_host = os.getenv('SMTP_HOST', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', '587'))
        self.smtp_user = os.getenv('SMTP_USER')
        self.smtp_password = os.getenv('SMTP_PASSWORD')
        self.smtp_use_tls = os.getenv('SMTP_USE_TLS', 'True').lower() == 'true'
        self.from_address = os.getenv('EMAIL_FROM_ADDRESS', self.smtp_user)
        self.from_name = os.getenv('EMAIL_FROM_NAME', 'Ramp Expense Reporting')

        # Validate configuration
        if not self.smtp_user or not self.smtp_password:
            raise ValueError("SMTP_USER and SMTP_PASSWORD must be set in .env file")

        if self.smtp_password == 'pjzpbdiqzqngfyhr':
            # Password is set (not a placeholder)
            pass

        print(f"✓ Email notifier initialized (SMTP: {self.smtp_host}:{self.smtp_port})")

    def send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None
    ) -> bool:
        """
        Send an email via SMTP

        Args:
            to_email: Recipient email address
            subject: Email subject line
            html_body: HTML-formatted email body
            text_body: Plain text fallback (optional)

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.from_name} <{self.from_address}>"
            msg['To'] = to_email

            # Add plain text fallback if provided
            if text_body:
                part1 = MIMEText(text_body, 'plain')
                msg.attach(part1)

            # Add HTML body
            part2 = MIMEText(html_body, 'html')
            msg.attach(part2)

            # Connect to SMTP server
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                if self.smtp_use_tls:
                    server.starttls()

                # Login
                server.login(self.smtp_user, self.smtp_password)

                # Send email
                server.send_message(msg)

            print(f"✓ Email sent to {to_email}")
            return True

        except smtplib.SMTPAuthenticationError:
            print(f"✗ SMTP authentication failed. Check your Gmail app password in .env")
            return False
        except smtplib.SMTPException as e:
            print(f"✗ SMTP error: {e}")
            return False
        except Exception as e:
            print(f"✗ Unexpected error sending email: {e}")
            return False

    def send_weekly_report_notification(
        self,
        recipient_email: str,
        recipient_name: str,
        report_url: str,
        metrics_summary: Dict
    ) -> bool:
        """
        Send weekly expense report notification to a manager

        Args:
            recipient_email: Manager's email address
            recipient_name: Manager's name
            report_url: Google Sheets URL for the report
            metrics_summary: Dictionary with week_range, total_spending, transaction_count, wow_change_pct

        Returns:
            True if sent successfully
        """
        week_range = metrics_summary.get('week_range', 'N/A')
        total_spending = metrics_summary.get('total_spending', 0)
        transaction_count = metrics_summary.get('transaction_count', 0)
        wow_change_pct = metrics_summary.get('wow_change_pct', 0)

        # Determine trend indicator
        if wow_change_pct > 0:
            trend_emoji = "📈"
            trend_text = "up"
            trend_color = "#d32f2f"  # Red
        elif wow_change_pct < 0:
            trend_emoji = "📉"
            trend_text = "down"
            trend_color = "#388e3c"  # Green
        else:
            trend_emoji = "➡️"
            trend_text = "unchanged"
            trend_color = "#757575"  # Gray

        # Email subject
        subject = f"Weekly Expense Report: {week_range}"

        # HTML email body
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .header {{
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 30px;
                    border-radius: 8px 8px 0 0;
                    text-align: center;
                }}
                .header h1 {{
                    margin: 0;
                    font-size: 24px;
                }}
                .content {{
                    background: #f9f9f9;
                    padding: 30px;
                    border-radius: 0 0 8px 8px;
                }}
                .metric-box {{
                    background: white;
                    padding: 20px;
                    margin: 15px 0;
                    border-radius: 6px;
                    border-left: 4px solid #667eea;
                }}
                .metric-label {{
                    font-size: 12px;
                    text-transform: uppercase;
                    color: #888;
                    margin-bottom: 5px;
                }}
                .metric-value {{
                    font-size: 28px;
                    font-weight: bold;
                    color: #333;
                }}
                .trend {{
                    display: inline-block;
                    padding: 5px 12px;
                    border-radius: 20px;
                    font-size: 14px;
                    font-weight: bold;
                    margin-top: 10px;
                }}
                .cta-button {{
                    display: inline-block;
                    background: #667eea;
                    color: white;
                    padding: 15px 40px;
                    text-decoration: none;
                    border-radius: 6px;
                    font-weight: bold;
                    margin: 20px 0;
                }}
                .cta-button:hover {{
                    background: #5568d3;
                }}
                .footer {{
                    text-align: center;
                    color: #888;
                    font-size: 12px;
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #ddd;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>💳 Weekly Expense Report</h1>
                <p style="margin: 10px 0 0 0; opacity: 0.9;">{week_range}</p>
            </div>

            <div class="content">
                <p>Hi {recipient_name},</p>

                <p>Your team's weekly expense report is ready for review.</p>

                <div class="metric-box">
                    <div class="metric-label">Total Team Spending</div>
                    <div class="metric-value">${total_spending:,.2f}</div>
                    <div class="metric-label" style="margin-top: 10px;">{transaction_count} transactions</div>
                </div>

                <div class="metric-box">
                    <div class="metric-label">Week-over-Week Change</div>
                    <div class="trend" style="background-color: {trend_color}20; color: {trend_color};">
                        {trend_emoji} {abs(wow_change_pct):.1f}% {trend_text}
                    </div>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{report_url}" class="cta-button">📊 View Full Report</a>
                </div>

                <p style="font-size: 14px; color: #666;">
                    The full report includes breakdowns by employee, category, and merchant.
                    You can add notes or comments directly in the spreadsheet.
                </p>
            </div>

            <div class="footer">
                <p>This is an automated report from Ramp Expense Reporting</p>
                <p>Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p ET')}</p>
            </div>
        </body>
        </html>
        """

        # Plain text fallback
        text_body = f"""
Weekly Expense Report: {week_range}

Hi {recipient_name},

Your team's weekly expense report is ready for review.

TOTAL TEAM SPENDING: ${total_spending:,.2f}
Transactions: {transaction_count}

Week-over-Week: {wow_change_pct:+.1f}% {trend_text}

View full report: {report_url}

The full report includes breakdowns by employee, category, and merchant.

---
This is an automated report from Ramp Expense Reporting
Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p ET')}
        """

        return self.send_email(
            to_email=recipient_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body
        )

    def send_test_email(self, to_email: str) -> bool:
        """
        Send a test email to verify SMTP configuration

        Args:
            to_email: Email address to send test to

        Returns:
            True if sent successfully
        """
        subject = "Test Email - Ramp Expense Reporting"

        html_body = """
        <!DOCTYPE html>
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <h2 style="color: #667eea;">✓ Email Configuration Test</h2>
            <p>This is a test email from your Ramp Expense Reporting system.</p>
            <p>If you're reading this, your email configuration is working correctly!</p>
            <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
            <p style="color: #888; font-size: 12px;">
                Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}
            </p>
        </body>
        </html>
        """.replace('{datetime.now().strftime(\'%B %d, %Y at %I:%M %p\')}',
                    datetime.now().strftime('%B %d, %Y at %I:%M %p'))

        text_body = f"""
✓ Email Configuration Test

This is a test email from your Ramp Expense Reporting system.
If you're reading this, your email configuration is working correctly!

Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}
        """

        return self.send_email(
            to_email=to_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body
        )


def main():
    """Test the email notifier"""
    try:
        print("=" * 60)
        print("Email Notifier Test")
        print("=" * 60)

        # Initialize notifier
        notifier = EmailNotifier()

        # Get email from environment or use default
        test_email = os.getenv('ADMIN_EMAIL', os.getenv('SMTP_USER'))

        if not test_email:
            print("\n✗ No email address found in .env (ADMIN_EMAIL or SMTP_USER)")
            return 1

        print(f"\nSending test email to: {test_email}")

        # Send test email
        success = notifier.send_test_email(test_email)

        if success:
            print("\n" + "=" * 60)
            print("✓ Email notifier test passed!")
            print(f"📧 Check {test_email} for the test message")
            print("=" * 60)
            return 0
        else:
            print("\n✗ Email test failed - check your SMTP configuration in .env")
            return 1

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
