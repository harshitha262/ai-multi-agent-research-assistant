"""Tests for /api/quiz/* (MCQ generation, submission, scoring)."""
import io


def _upload_sample_document(client, auth_headers):
    content = (
        b"Photosynthesis is the process by which green plants convert sunlight into chemical energy. "
        b"This process occurs primarily in the chloroplasts of plant cells. "
        b"Chlorophyll is the green pigment responsible for absorbing light energy. "
        b"Oxygen is released as a byproduct of photosynthesis. "
        b"Carbon dioxide and water are the primary raw materials consumed during this process. "
        b"Glucose is the sugar molecule produced and stored as usable energy by the plant."
    )
    files = {"file": ("photosynthesis.txt", io.BytesIO(content), "text/plain")}
    response = client.post("/api/documents/upload", files=files, headers=auth_headers)
    return response.json()["id"]


def test_generate_quiz(client, auth_headers):
    document_id = _upload_sample_document(client, auth_headers)
    response = client.post(
        "/api/quiz/generate",
        json={"document_id": document_id, "num_questions": 3},
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert len(body["questions"]) >= 1
    for q in body["questions"]:
        assert len(q["options"]) == 4


def test_submit_quiz_and_get_score(client, auth_headers):
    document_id = _upload_sample_document(client, auth_headers)
    quiz_response = client.post(
        "/api/quiz/generate",
        json={"document_id": document_id, "num_questions": 3},
        headers=auth_headers,
    )
    quiz = quiz_response.json()

    # Answer everything with option "A" — score is whatever it is, the point
    # is that scoring math + persistence work end-to-end.
    answers = {str(q["id"]): "A" for q in quiz["questions"]}
    submit_response = client.post(
        "/api/quiz/submit",
        json={"quiz_id": quiz["id"], "answers": answers},
        headers=auth_headers,
    )
    assert submit_response.status_code == 200
    result = submit_response.json()
    assert result["total_questions"] == len(quiz["questions"])
    assert 0 <= result["score"] <= 100
    assert len(result["breakdown"]) == len(quiz["questions"])


def test_quiz_on_nonexistent_document_returns_404(client, auth_headers):
    response = client.post(
        "/api/quiz/generate",
        json={"document_id": 999999, "num_questions": 3},
        headers=auth_headers,
    )
    assert response.status_code == 404
