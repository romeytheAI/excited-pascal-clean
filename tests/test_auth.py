import pytest
from db.auth import hash_password, verify_password, seed_default_admin
from db.models import User
from db.session import SessionLocal, init_db

def test_hash_and_verify_password():
    pw = "supersecret123"
    pw_hash, salt = hash_password(pw)
    assert pw_hash is not None
    assert salt is not None
    assert len(pw_hash) > 0
    assert len(salt) > 0

    # Successful verification
    assert verify_password(pw, pw_hash, salt) is True

    # Failed verification (wrong password)
    assert verify_password("wrongpassword", pw_hash, salt) is False

    # Failed verification (wrong salt)
    _, wrong_salt = hash_password(pw)
    assert verify_password(pw, pw_hash, wrong_salt) is False

def test_verify_password_exception_handling():
    # Invalid salt format (not hex) should trigger exception and return False safely
    assert verify_password("password", "hash", "non_hex_salt") is False

def test_seed_default_admin():
    init_db()
    db = SessionLocal()
    try:
        # Clear users table first
        db.query(User).delete()
        db.commit()

        # Seed admin
        seed_default_admin(db)

        # Check seeded admin
        admin = db.query(User).filter(User.username == "erika").first()
        assert admin is not None
        assert admin.role == "Admin"
        assert admin.active is True
        assert verify_password("1234", admin.password_hash, admin.salt) is True

        # Run seeder again (should be idempotent / not add duplicate user)
        seed_default_admin(db)
        count = db.query(User).count()
        assert count == 1

        # Test seeding with exception/db error handling
        # Passing mock db that throws error
        class MockDB:
            def query(self, model):
                raise Exception("DB Connection Refused")
            def rollback(self):
                self.rolled_back = True
        
        mock_db = MockDB()
        seed_default_admin(mock_db)
        assert mock_db.rolled_back is True

    finally:
        db.close()
