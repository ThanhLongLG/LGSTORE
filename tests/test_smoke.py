def test_login_page_opens(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert 'name="identity"' in response.text