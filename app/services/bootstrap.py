"""Create an initial manager from secrets, without overwriting existing users."""
import logging
import os

from app.database import SessionLocal
from app.models import ManagerUser
from app.security import hash_password

logger = logging.getLogger("aiic.bootstrap")

def bootstrap_manager():
    email = os.environ.get("MANAGER_EMAIL", "").strip().lower()
    password = os.environ.get("MANAGER_PASSWORD", "")
    name = os.environ.get("MANAGER_NAME", "").strip()
    if not (email and name and len(password) >= 12):
        return
    with SessionLocal() as db:
        if db.query(ManagerUser).first():
            return
        db.add(ManagerUser(email=email, full_name=name,
                           password_hash=hash_password(password), is_active=True))
        db.commit()
        logger.info("Initial manager account created")
