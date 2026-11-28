def test_pages_render(client):
    for url in [
        "/",
        "/compare",
        "/compare/data",
        "/compare/data/results?gb=12",
        "/compare/momo/results",
        "/compare/bank/results?current=msingi",
        "/compare/remit/results",
        "/compare/power/results?kwh=60",
        "/compare/insurance/results",
        "/providers",
        "/providers/kamau",
        "/indicators",
        "/indicators/hhi",
        "/indicators/dispersion",
        "/indicators/switching",
        "/indicators/complaints",
        "/indicators/availability",
        "/indicators/barriers",
        "/community",
        "/methodology",
        "/data-sources",
        "/login",
        "/register",
        "/correction",
        "/health",
    ]:
        r = client.get(url)
        assert r.status_code == 200, (url, r.status_code, r.text[:300])


def test_api_docs_page_is_self_contained(client):
    """The default Swagger page loads scripts from a CDN, which the CSP blocks; ours is server-rendered."""
    r = client.get("/docs")
    assert r.status_code == 200
    assert '<script src="http' not in r.text and "cdn." not in r.text
    assert "/api/v1/prices" in r.text and "Authorization: Bearer" in r.text and "Pilot build" in r.text
    assert client.get("/openapi.json").status_code == 200
