from bson import ObjectId
from bson.errors import InvalidId

def safe_objectid(value):
    """
    Convert a value to ObjectId safely.
    Returns ObjectId if value is a valid 24‑character hex string or ObjectId,
    otherwise returns None.
    """
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(value)
    except (InvalidId, TypeError, ValueError):
        return None