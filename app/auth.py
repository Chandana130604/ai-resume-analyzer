import bcrypt
from database import get_db
from bson import ObjectId

def register_user(name, email, password, role="candidate"):
    db = get_db()
    # Check existing user
    if db.users.find_one({"email": email}):
        return False, "Email already registered"
    # Hash password
    hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    # Insert user
    db.users.insert_one({
        "name": name,
        "email": email,
        "password_hash": hashed_password,
        "role": role
    })
    return True, "Registration successful"

def login_user(email, password):
    db = get_db()
    user = db.users.find_one({"email": email})
    if not user:
        return False, "User not found"
    if bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        # Convert ObjectId to string for JSON compatibility
        user["_id"] = str(user["_id"])
        return True, user
    else:
        return False, "Incorrect password"