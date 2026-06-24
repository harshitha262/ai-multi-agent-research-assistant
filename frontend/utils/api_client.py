"""
Thin API client used by every Streamlit page to talk to the FastAPI backend.

Keeping all `requests` calls in one place means:
  * the JWT auth header is attached consistently everywhere
  * error handling / messaging is consistent everywhere
  * the backend URL is configured once (BACKEND_URL env var)
"""
import os
import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
TIMEOUT = 60


def _headers() -> dict:
    token = st.session_state.get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _handle(response: requests.Response):
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except Exception:
            detail = response.text
        raise APIError(detail, response.status_code)
    if response.status_code == 204:
        return None
    try:
        return response.json()
    except ValueError:
        return None


class APIError(Exception):
    def __init__(self, detail, status_code):
        self.detail = detail
        self.status_code = status_code
        super().__init__(str(detail))


def get(path: str, params: dict | None = None):
    r = requests.get(f"{BACKEND_URL}{path}", headers=_headers(), params=params, timeout=TIMEOUT)
    return _handle(r)


def post(path: str, json: dict | None = None, data: dict | None = None, files: dict | None = None):
    r = requests.post(f"{BACKEND_URL}{path}", headers=_headers(), json=json, data=data, files=files, timeout=TIMEOUT)
    return _handle(r)


def delete(path: str):
    r = requests.delete(f"{BACKEND_URL}{path}", headers=_headers(), timeout=TIMEOUT)
    return _handle(r)


def download(path: str) -> bytes:
    r = requests.get(f"{BACKEND_URL}{path}", headers=_headers(), timeout=TIMEOUT)
    if r.status_code >= 400:
        raise APIError(r.text, r.status_code)
    return r.content


# ------------------------------------------------------------------ auth ----
def login(username: str, password: str) -> dict:
    r = requests.post(
        f"{BACKEND_URL}/api/auth/login",
        data={"username": username, "password": password},
        timeout=TIMEOUT,
    )
    return _handle(r)


def register(username: str, email: str, password: str, full_name: str = "") -> dict:
    return post("/api/auth/register", json={
        "username": username, "email": email, "password": password, "full_name": full_name,
    })
