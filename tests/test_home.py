def test_the_home_page_leads_to_the_interactive_docs(api):
    response = api.get("/", follow_redirects=True)

    assert response.status_code == 200
    assert response.url.path == "/docs"
