def test_login_success(client):
    res = client.post('/login', data={'username': 'admin', 'password': 'admin123'}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Dashboard" in res.data or b"Operational Screening Dashboard" in res.data


def test_login_failure(client):
    res = client.post('/login', data={'username': 'admin', 'password': 'wrongpassword'}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Invalid username" in res.data


def test_protected_route_redirect(client):
    res = client.get('/dashboard')
    assert res.status_code == 302
    assert '/login' in res.headers['Location']


def test_logout(auth_client):
    res = auth_client.post('/logout', follow_redirects=True)
    assert res.status_code == 200
    assert b"logged out successfully" in res.data
