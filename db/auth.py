import os
import time
import uuid
import hashlib
import hmac
from db.models import User

def hash_password(password: str, salt: str = None) -> tuple[str, str]:
    """Hash a password using PBKDF2 with SHA-256 and 100,000 iterations."""
    if salt is None:
        salt = os.urandom(32).hex()
    
    salt_bytes = bytes.fromhex(salt)
    pw_bytes = password.encode("utf-8")
    
    # Standard pbkdf2
    dk = hashlib.pbkdf2_hmac("sha256", pw_bytes, salt_bytes, 100000)
    return dk.hex(), salt

def verify_password(password: str, pw_hash: str, salt: str) -> bool:
    """Verify password by hashing it and comparing digest securely."""
    try:
        new_hash, _ = hash_password(password, salt)
        return hmac.compare_digest(pw_hash, new_hash)
    except Exception:
        return False

def seed_default_admin(db):
    """Seed the default administrator (erika / 1234) if the users table is empty."""
    try:
        count = db.query(User).count()
        if count == 0:
            pw_hash, salt = hash_password("1234")
            admin_user = User(
                id=str(uuid.uuid4()),
                username="erika",
                email="admin@ohiodpstriage.com",
                role="Admin",
                password_hash=pw_hash,
                salt=salt,
                active=True,
                created_at=time.strftime("%Y-%m-%d %H:%M:%S")
            )
            db.add(admin_user)
            db.commit()
            print("[Auth] Successfully seeded default administrator: erika / 1234")
    except Exception as e:
        db.rollback()
        print(f"[Auth] Error seeding default admin: {e}")
