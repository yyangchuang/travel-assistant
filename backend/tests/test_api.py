import orjson
import pytest
from fastapi.testclient import TestClient

from app.core.security import create_token
from app.main import app

TEST_USER_ID = "00000000-0000-0000-0000-000000000001"
AUTH = {"Authorization": f"Bearer {create_token(TEST_USER_ID)}"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def _events(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        name, data = None, None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: "):]
            elif line.startswith("data: "):
                data = orjson.loads(line[len("data: "):])
        if name:
            events.append((name, data or {}))
    return events


def test_health(client: TestClient):
    payload = client.get("/api/health").json()
    assert payload["status"] == "ok"
    assert payload["db"] in {"configured", "disabled"}


def test_root(client: TestClient):
    assert client.get("/").json()["api"] == "/api"


def test_chat_itinerary(client: TestClient):
    response = client.post(
        "/api/chat",
        json={"message": "帮我规划 10 月去成都 4 天，人文为主，两个人"},
        headers=AUTH,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] == "itinerary"
    assert payload["reply"]
    assert payload["card"]["days"]
    assert len(payload["card"]["days"]) == 4
    assert payload["chips"]
    assert payload["conversation_id"]


def test_chat_stream_events(client: TestClient):
    response = client.post(
        "/api/chat/stream", json={"message": "帮我规划 3 天成都，自然为主"}, headers=AUTH
    )
    assert response.status_code == 200
    events = _events(response.text)
    names = [name for name, _ in events]
    assert "done" in names
    assert "card" in names
    card_event = next(data for name, data in events if name == "card")
    assert card_event["card"]["days"]
    token_events = [data for name, data in events if name == "token"]
    assert token_events and any(item.get("text") for item in token_events)


def test_chat_history_requires_database(client: TestClient):
    response = client.get("/api/chat/history", params={"conversation_id": "x"}, headers=AUTH)
    assert response.status_code == 503


def test_chat_requires_login(client: TestClient):
    assert client.post("/api/chat", json={"message": "成都 2 天"}).status_code == 401
    assert client.post("/api/chat/stream", json={"message": "成都 2 天"}).status_code == 401


def test_weather(client: TestClient):
    payload = client.get("/api/weather", params={"city": "成都", "days": 3}).json()
    assert payload["city"] == "成都"
    assert len(payload["days"]) == 3
    assert payload["days"][0]["temp"]


def test_budget(client: TestClient):
    payload = client.post(
        "/api/budget/estimate", json={"city": "成都", "days": 4, "people": 2, "tier": "comfort"}
    ).json()
    assert sum(part["v"] for part in payload["budget"]["parts"]) == 100
    assert payload["total_low"] < payload["total_high"]


def test_poi_search(client: TestClient):
    payload = client.get("/api/poi/search", params={"city": "成都市", "category": "人文"}).json()
    assert payload["city"] == "成都"
    assert payload["total"] > 0
    poi_id = payload["items"][0]["id"]
    assert client.get(f"/api/poi/{poi_id}").status_code == 200
    assert client.get("/api/poi/not-exist").status_code == 404


def test_translate(client: TestClient):
    payload = client.post("/api/translate", json={"text": "谢谢", "target": "en"}).json()
    assert payload["translated"] == "Thank you."
    assert payload["engine"] == "phrasebook"


def test_faq(client: TestClient):
    payload = client.post("/api/faq", json={"question": "成都火锅怎么点", "city": "成都"}).json()
    assert payload["answer"]
    assert payload["citations"]


def test_map_city_points(client: TestClient):
    payload = client.get("/api/map/points", params={"city": "成都"}).json()
    assert payload["total"] > 0
    assert payload["center"]["lat"]


def test_map_from_card(client: TestClient):
    card = {
        "title": "成都 · 人文二日",
        "sub": "10/12 – 10/13 · 2 天 1 晚 · 2 人",
        "days": [
            {
                "label": "D1",
                "date": "10/12 周六",
                "cond": "多云",
                "temp": "21° / 27°",
                "tip": "适合户外",
                "items": [{"no": 1, "time": "09:30", "name": "宽窄巷子", "desc": "老成都街巷", "tone": "blue"}],
            }
        ],
        "budget": {"people": "2 人估算", "total": "¥1,000–1,200", "parts": [{"k": "交通", "v": 100, "c": "k1"}]},
    }
    response = client.post("/api/map/points", json={"city": "成都", "card": card})
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_trips_requires_database(client: TestClient):
    assert client.get("/api/trips", headers=AUTH).status_code == 503
    assert client.post("/api/trips", json={"destination": "成都", "days": 2}, headers=AUTH).status_code == 503


def test_trips_requires_login(client: TestClient):
    assert client.get("/api/trips").status_code == 401
    assert client.post("/api/trips", json={"destination": "成都", "days": 2}).status_code == 401


def test_user_login_requires_database(client: TestClient):
    assert client.post("/api/users/login", json={"openid": "demo"}).status_code == 503