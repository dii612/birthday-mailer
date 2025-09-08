import os
import smtplib
import pandas as pd
from datetime import datetime, timedelta
from email.message import EmailMessage

try:
    # Py3.9+ chuẩn
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo  # pip install backports.zoneinfo tzdata

# ====== Cấu hình ======
TIMEZONE = "Asia/Ho_Chi_Minh"
CSV_PATH = "birthdays.csv"

# Bắt buộc: cấu hình SMTP qua biến môi trường
SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
MAIL_FROM = os.getenv("MAIL_FROM", SMTP_USER or "")
MAIL_TO = [e.strip() for e in (os.getenv("MAIL_TO", "")).split(",") if e.strip()]

def today_local():
    return datetime.now(ZoneInfo(TIMEZONE))

def get_week_range_mo_su(dt):
    monday = (dt - timedelta(days=dt.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = monday + timedelta(days=6)
    return monday, sunday

def load_birthdays(csv_path):
    df = pd.read_csv(csv_path)
    if "Name" not in df.columns or "Birthday" not in df.columns:
        raise ValueError("CSV phải có 2 cột: Name, Birthday (YYYY-MM-DD)")
    df["Birthday"] = pd.to_datetime(df["Birthday"], format="%Y-%m-%d", errors="coerce")
    df = df.dropna(subset=["Birthday"])
    df["MonthDay"] = df["Birthday"].dt.strftime("%m-%d")
    return df

def pick_this_week_birthdays(df, monday):
    week_days = [(monday + timedelta(days=i)).strftime("%m-%d") for i in range(7)]
    upcoming = df[df["MonthDay"].isin(week_days)].copy()
    this_year = monday.year
    upcoming["ThisYearDate"] = pd.to_datetime(
        upcoming["MonthDay"].apply(lambda md: f"{this_year}-{md}"),
        format="%Y-%m-%d",
        errors="coerce",
    )
    upcoming = upcoming.sort_values("ThisYearDate", kind="stable")
    return upcoming

def build_email(upcoming, monday, sunday):
    subject = f"Sinh nhật tuần {monday.strftime('%d/%m')}–{sunday.strftime('%d/%m')}"
    lines = ["🎉 Sinh nhật trong tuần này:", ""]
    for _, row in upcoming.iterrows():
        lines.append(f"- {row['Name']} ({row['ThisYearDate'].strftime('%d/%m')})")

    text_body = "\n".join(lines)

    html_items = "".join(
        f"<li><strong>{row['Name']}</strong> ({row['ThisYearDate'].strftime('%d/%m')})</li>"
        for _, row in upcoming.iterrows()
    )
    html_body = f"""
    <div>
      <p>🎉 <strong>Sinh nhật trong tuần này</strong> ({monday.strftime('%d/%m')}–{sunday.strftime('%d/%m')}):</p>
      <ul>
        {html_items}
      </ul>
    </div>
    """

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = MAIL_FROM
    msg["To"] = ", ".join(MAIL_TO)
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    return msg

def send_email(msg):
    if not (SMTP_HOST and SMTP_PORT and SMTP_USER and SMTP_PASS and MAIL_FROM and MAIL_TO):
        return
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.ehlo()
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)

def main():
    now = today_local()
    if now.weekday() != 0:
        return

    monday, sunday = get_week_range_mo_su(now)
    try:
        df = load_birthdays(CSV_PATH)
    except Exception:
        return

    upcoming = pick_this_week_birthdays(df, monday)
    if upcoming.empty:
        return

    msg = build_email(upcoming, monday, sunday)
    send_email(msg)

if __name__ == "__main__":
    main()
