def test_api_dashboard_stats(client):
    res = client.get('/api/dashboard/stats')
    assert res.status_code == 200
    json_data = res.get_json()
    assert json_data['status'] == 'success'
    assert 'total_screenings' in json_data['data']


def test_api_watchlist(client):
    res = client.get('/api/watchlist')
    assert res.status_code == 200
    json_data = res.get_json()
    assert json_data['status'] == 'success'
    assert isinstance(json_data['data'], list)
