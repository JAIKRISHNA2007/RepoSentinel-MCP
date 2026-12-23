from shop.auth import verify_user

def test_active_user():
    assert verify_user('demo')
