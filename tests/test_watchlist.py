from services.watchlist_service import check_demo_watchlist, add_watchlist_record


def test_demo_watchlist_lookup(app):
    with app.app_context():
        add_watchlist_record('WLTEST99', 'SUSPECT X', 'Simulated Watchlist Notice')
        res = check_demo_watchlist('WLTEST99')
        assert res['is_match'] is True
        assert 'DEMO WATCHLIST MATCH' in res['message']


def test_watchlist_no_match(app):
    with app.app_context():
        res = check_demo_watchlist('CLEAN_DOC_1234')
        assert res['is_match'] is False
