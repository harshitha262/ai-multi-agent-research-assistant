"""Tests for /api/reports/*, /api/dashboard/*, and /api/analytics."""


def test_generate_report_from_topic(client, auth_headers):
    response = client.post(
        "/api/reports/generate",
        json={"title": "Test Report on Renewable Energy", "topic": "Solar and wind power adoption trends"},
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Test Report on Renewable Energy"
    assert body["filepath"]


def test_download_generated_report(client, auth_headers):
    gen_response = client.post(
        "/api/reports/generate",
        json={"title": "Downloadable Report", "topic": "A short test topic"},
        headers=auth_headers,
    )
    report_id = gen_response.json()["id"]

    download_response = client.get(f"/api/reports/{report_id}/download", headers=auth_headers)
    assert download_response.status_code == 200
    assert download_response.headers["content-type"] == "application/pdf"
    assert len(download_response.content) > 0


def test_report_requires_at_least_one_source(client, auth_headers):
    response = client.post(
        "/api/reports/generate",
        json={"title": "Empty Report"},
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_dashboard_summary(client, auth_headers):
    response = client.get("/api/dashboard/summary", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert "total_documents" in body
    assert "average_quiz_score" in body


def test_analytics_endpoint(client, auth_headers):
    # Generate at least one event so the response has data to shape-check.
    client.post("/api/chat", json={"message": "Hello", "agent": "research"}, headers=auth_headers)

    response = client.get("/api/analytics", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert "agent_usage" in body
    assert "messages_per_day" in body
    assert any(item["agent_name"] == "research" for item in body["agent_usage"])
