def test_index_has_theme_toggle(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'id="theme-toggle"' in html
    assert "/static/theme.js" in html


def test_theme_assets_served(client):
    js = client.get("/static/theme.js")
    assert js.status_code == 200
    assert "theme-toggle" in js.get_data(as_text=True)

    css = client.get("/static/styles.css").get_data(as_text=True)
    assert ':root[data-theme="dark"]' in css
