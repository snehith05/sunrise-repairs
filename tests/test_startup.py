from concurrent.futures import ThreadPoolExecutor

from app.database import open_database


def test_the_home_page_leads_to_the_interactive_docs(api):
    response = api.get("/", follow_redirects=True)

    assert response.status_code == 200
    assert response.url.path == "/docs"


def test_several_servers_can_start_together_on_a_new_database(tmp_path):
    with ThreadPoolExecutor(8) as servers:
        engines = list(servers.map(open_database, [tmp_path / "new.db"] * 8))

    for engine in engines:
        engine.dispose()
