def test_pages_render(client):
    for url in ["/", "/compare", "/compare/data", "/compare/data/results?gb=12", "/compare/momo/results", "/compare/bank/results?current=msingi",
                "/compare/remit/results", "/compare/power/results?kwh=60", "/compare/insurance/results", "/providers", "/providers/kamau", "/indicators",
                "/indicators/hhi", "/indicators/dispersion", "/indicators/switching", "/indicators/complaints", "/indicators/availability", "/indicators/barriers",
                "/community", "/methodology", "/data-sources", "/login", "/register", "/correction", "/health"]:
        r = client.get(url)
        assert r.status_code == 200, (url, r.status_code, r.text[:300])
