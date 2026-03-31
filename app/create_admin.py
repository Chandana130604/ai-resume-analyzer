import bcrypt
from database import get_db
from pymongo import errors

def create_admin():
    db = get_db()
    email = "admin@jobscan.ai"
    password = "admin123"
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    try:
        db.users.insert_one({
            "name": "Admin",
            "email": email,
            "password_hash": hashed,
            "role": "admin"
        })
        print("Admin user created successfully.")
    except errors.DuplicateKeyError:
        print("Admin user already exists.")
    except Exception as e:
        print(f"Error creating admin: {e}")

if __name__ == "__main__":
    create_admin()