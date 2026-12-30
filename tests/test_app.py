import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    # Each test gets its own empty database, so your real data is never touched.
    return create_app(f"sqlite:///{tmp_path / 'test.db'}").test_client()


def add(client, start, end, category_id=1, title="Calc"):
    return client.post("/api/entries", json={
        "title": title, "start": start, "end": end, "category_id": category_id,
    })


def hours(client, start, end):
    stats = client.get("/api/stats", query_string={"start": start, "end": end}).json
    return {c["name"]: c["hours"] for c in stats}


def test_page_loads(client):
    assert client.get("/").status_code == 200


def test_hours_add_up_per_category(client):
    add(client, "2027-01-27T09:00", "2027-01-27T11:30")
    add(client, "2027-01-28T09:00", "2027-01-28T10:00")
    add(client, "2027-01-28T19:00", "2027-01-28T22:00", category_id=2)
    result = hours(client, "2027-01-01T00:00", "2027-02-01T00:00")
    assert result["Studying"] == 3.5
    assert result["Social"] == 3


def test_entry_across_midnight_is_split_between_days(client):
    add(client, "2027-01-27T22:00", "2027-01-28T01:00")
    assert hours(client, "2027-01-27T00:00", "2027-01-28T00:00")["Studying"] == 2
    assert hours(client, "2027-01-28T00:00", "2027-01-29T00:00")["Studying"] == 1


@pytest.mark.parametrize("end", ["2027-01-27T09:00", "2027-01-27T08:00", "2027-01-29T09:00", "soon"])
def test_bad_end_times_are_rejected(client, end):
    assert add(client, "2027-01-27T09:00", end).status_code == 400


def test_edit_and_delete(client):
    entry_id = add(client, "2027-01-27T09:00", "2027-01-27T10:00").json["id"]
    url = f"/api/entries/{entry_id}"
    assert client.patch(url, json={"end": "2027-01-27T12:00"}).json["end"] == "2027-01-27T12:00:00"
    assert client.patch(url, json={"end": "2027-01-27T07:00"}).status_code == 400
    assert hours(client, "2027-01-27T00:00", "2027-01-28T00:00")["Studying"] == 3
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404


def test_custom_categories(client):
    gaming = {"name": "Gaming", "color": "#6a4ce2"}
    assert client.post("/api/categories", json=gaming).status_code == 201
    assert client.post("/api/categories", json={**gaming, "name": "gaming"}).status_code == 409
    assert client.post("/api/categories", json={"name": "Bad", "color": "red"}).status_code == 400


def test_category_in_use_cannot_be_deleted(client):
    add(client, "2027-01-27T09:00", "2027-01-27T10:00")
    assert client.delete("/api/categories/1").status_code == 409
    assert client.delete("/api/categories/2").status_code == 204
