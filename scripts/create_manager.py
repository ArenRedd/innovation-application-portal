"""CLI helper to create or update a hashed AIIC manager account.

Usage:
    python scripts/create_manager.py
    # or with environment variables:
    MANAGER_EMAIL=... MANAGER_NAME=... MANAGER_PASSWORD=... python scripts/create_manager.py
"""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal, init_db
from app.models import ManagerUser
from app.security import hash_password


def main() -> None:
    init_db()
    email = (os.getenv("MANAGER_EMAIL") or input("Manager email: ")).strip().lower()
    full_name = (os.getenv("MANAGER_NAME") or input("Manager full name: ")).strip()
    password = os.getenv("MANAGER_PASSWORD") or getpass.getpass("Manager password: ")

    if not email or not full_name or len(password) < 8:
        raise SystemExit("Error: email, full name, and a password of at least 8 characters are required.")

    db = SessionLocal()
    try:
        existing = db.query(ManagerUser).filter(ManagerUser.email == email).first()
        if existing:
            existing.full_name = full_name
            existing.password_hash = hash_password(password)
            existing.is_active = True
            db.commit()
            print(f"Updated manager account: {email}")
        else:
            db.add(
                ManagerUser(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    is_active=True,
                )
            )
            db.commit()
            print(f"Created manager account: {email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
