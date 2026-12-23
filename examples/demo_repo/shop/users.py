from .auth import verify_user

def get_user(name):
    return {'name': name} if verify_user(name) else None
