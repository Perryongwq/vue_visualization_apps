import smtplib, os, sys, json

# Import the email modules we'll need
from email.message import EmailMessage
from amqp_logger2 import amqp_logger2
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
import logging
from util.utilfunc import utilfunc

logger = logging.getLogger(__name__)

format = "%Y/%m/%d %H:%M:%S"


def error_log(ic, config, funcname, msg):
    util = utilfunc(config["APP_NAME"], funcname)
    detailerror = util.amqp_message(msg)
    print(f"Error in {funcname}: {detailerror}")
    logger.error(f"{datetime.now()} {funcname} error: {detailerror}")
    ic(f"{datetime.now()} {funcname} error: {msg}")
    util.send_critical(msg)


class sendmail:
    def __init__(self, mto="", mfrom="", mcc="", applicationid=""):
        self.mhosts = "172.24.128.80"
        self.mto = mto
        self.mfrom = mfrom
        self.mcc = mcc
        self.applicationid = f"{applicationid}.mailsender"
        self.amqplogger = amqp_logger2()

    def sendthis(self, msubject, messages):
        msg = EmailMessage()
        msg.set_content(messages)
        msg["Subject"] = msubject
        msg["From"] = self.mfrom
        msg["To"] = self.mto
        msg["Cc"] = self.mcc

        server = smtplib.SMTP(self.mhosts)
        try:
            server.send_message(msg)
        except:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            cdatetime = datetime.now().strftime(format)
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            errmsg = f"{cdatetime} : {exc_type} : {fname} : {exc_tb.tb_lineno}"
            MQmessage = json.dumps(
                {"programs": self.applicationid, "functions": "main", "errors": errmsg}
            )
            self.amqplogger.send_critical(MQmessage)
            print(MQmessage)
        server.quit()

    def sendmailhtmlformat(self, msubject, messages):
        msg = MIMEMultipart()

        # msg.set_content(messages)
        msg["Subject"] = msubject
        msg["From"] = self.mfrom
        msg["To"] = self.mto
        msg["Cc"] = self.mcc

        msg.attach(MIMEText(messages, "html"))
        # msg.attach(MIMEText(messages.encode('utf-8'), 'html', 'utf-8'))
        server = smtplib.SMTP(self.mhosts)
        try:
            server.send_message(msg)
        except Exception as e:

            exc_type, exc_obj, exc_tb = sys.exc_info()
            cdatetime = datetime.now().strftime(format)
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            errmsg = f"{cdatetime} : {exc_type} : {fname} : {exc_tb.tb_lineno} : {e}"
            MQmessage = json.dumps(
                {"programs": self.applicationid, "functions": "main", "errors": errmsg}
            )
            self.amqplogger.send_critical(MQmessage)
            print(MQmessage)
        server.quit()

    def __del__(self):
        print("sendmail destructor called")


def program_error_email_content(
    error_type="System Error", source_name=None, details=None
):
    """
    Generate email content for system errors.

    Args:
        error_type (str): Type of system error (e.g., "System Error", "Service Unavailable", "Critical Failure")
        source_name (str): Name of the system component, service, or module that encountered the error
        details (dict or str): Additional details about the error. Can be a dictionary or string.

    Returns:
        tuple: (subject, description) - Email subject and HTML body
    """
    # Default values
    if source_name is None:
        source_name = "the system"

    # Prepare the email subject
    subject = f"System Alert: {error_type}"

    # Build the description
    description = f"""
        <p>This is an automated system alert to notify you that a system error has been detected in <b>{source_name}</b>.</p>
        <p><b>Error Type:</b> {error_type}</p>
        <p><b>Details:</b></p>
    """

    # Add details if provided
    if details:
        if isinstance(details, dict):
            description += "<ul>"
            for key, value in details.items():
                description += f"<li><b>{key}:</b> {value}</li>"
            description += "</ul>"
        else:
            description += f"<p>{details}</p>"
    else:
        description += (
            f"<p>Please check the {source_name} system log file for more details.</p>"
        )

    # Add closing
    description += """
        <p><b>Action Required:</b> Please investigate this system error and take appropriate action to restore normal operation.</p>
        <p>Thank you.</p>
    """

    return subject, description


def sendErrorAlertEmail(
    emaildf, emailfunction, error_type="System Error", app_name=None, details=None
):
    try:
        subject, body = program_error_email_content(error_type, app_name, details)
        sendemail(subject, body, emailfunction, emaildf, app_name)

    except Exception as e:
        print("error in sendErrorAlertEmail")
        error_log("getemailsetting", app_name, e)


def draftcontentandsend(emailq, subject, body, APPLICATION_ID):
    try:

        # Combine the description and table
        html_content = f"""
        <html>
        <body>
            {body}
        </body>
        </html>
        """

        # Send the email
        emailq.sendmailhtmlformat(str(subject), str(html_content))
    except Exception as er:
        error_log(APPLICATION_ID, "draftcontentandsend", er)


def sendemail(subject, body, category, email, APPLICATION_ID):
    try:
        emailq = sendmail()

        filtered_df = email[email["RTO0010"] == category]

        # Send alert email to all PIC on the error lot no
        for index, row in filtered_df.iterrows():
            emailq.__init__(
                mto=row["RTO0013_02"],
                mfrom=row["RTO0013_01"],
                mcc=row["RTO0013_03"],
                applicationid=row["RTO0006"],
            )
            # emailq.__init__(mto='xxxx@murata.com',mfrom=row['rto0013_01'], mcc=row['rto0013_03'], applicationid=row['rto0006']) ==> for testing purpose
            draftcontentandsend(emailq, subject, body, APPLICATION_ID)

    except Exception as er:
        error_log(APPLICATION_ID, "sendemail", er)
