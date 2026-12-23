from shop.routes import user_route

def test_route():
    assert user_route('demo') == {'name': 'demo'}
