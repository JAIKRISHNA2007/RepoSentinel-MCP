from .users import get_user

def user_route(name):
    return get_user(name)
