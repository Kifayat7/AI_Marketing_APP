"""Background worker: publishes due scheduled posts every minute, expires subscriptions, sends reminders.
Run it ALWAYS-ON on a server:   python worker.py
or from a scheduler (GitHub Actions cron, see .github/workflows/maintenance.yml):   python worker.py --once"""
import sys, time
from database import init_db
from services.subscription_service import run_maintenance
from services.publishing_service import publish_due

if __name__ == "__main__":
    init_db()
    while True:
        print("maintenance:", run_maintenance(), flush=True)
        print("published:", publish_due(), flush=True)
        if "--once" in sys.argv:
            break
        time.sleep(60)
