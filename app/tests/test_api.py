import hashlib


def test_write_then_count(client):
    for seq in range(3):
        r = client.post("/api/write", json={"run_id": "run-1", "seq": seq})
        assert r.status_code == 201
        assert r.json() == {
            "run_id": "run-1",
            "seq": seq,
            "inserted": True,
            "instance_id": "i-test",
        }
    assert client.get("/api/runs/run-1/count").json() == {"run_id": "run-1", "count": 3}
    assert client.get("/api/runs/other/count").json()["count"] == 0


def test_write_is_idempotent(client):
    client.post("/api/write", json={"run_id": "r", "seq": 7})
    r = client.post("/api/write", json={"run_id": "r", "seq": 7})
    assert r.status_code == 201
    assert r.json()["inserted"] is False
    assert client.get("/api/runs/r/count").json()["count"] == 1


def test_missing_reports_only_absent_seqs(client):
    for seq in (0, 1, 3):
        client.post("/api/write", json={"run_id": "r", "seq": seq})
    r = client.post("/api/runs/r/missing", json={"seqs": [3, 2, 1, 0, 4, 2]})
    assert r.json() == {"run_id": "r", "checked": 5, "missing": [2, 4]}


def test_missing_with_empty_list(client):
    assert client.post("/api/runs/r/missing", json={"seqs": []}).json()["missing"] == []


def test_checksum_is_order_independent_and_deterministic(client, store):
    empty = client.get("/api/checksum").json()
    assert empty == {
        "rows": 0,
        "checksum": hashlib.md5(b"").hexdigest(),  # noqa: S324
        "excluded_run": None,
    }

    for run_id, seq in [("b", 1), ("a", 2), ("a", 1)]:
        client.post("/api/write", json={"run_id": run_id, "seq": seq})
    body = client.get("/api/checksum").json()
    assert body["rows"] == 3
    assert body["checksum"] == hashlib.md5(b"a:1,a:2,b:1").hexdigest()  # noqa: S324


def test_checksum_can_exclude_the_run_being_written(client):
    """Before/after a wave: older rows must hash the same while k6 keeps writing a new run."""
    client.post("/api/write", json={"run_id": "old", "seq": 1})
    before = client.get("/api/checksum").json()
    for seq in range(5):
        client.post("/api/write", json={"run_id": "wave", "seq": seq})
    after = client.get("/api/checksum", params={"exclude_run": "wave"}).json()
    assert (after["rows"], after["checksum"]) == (before["rows"], before["checksum"])
    assert after["excluded_run"] == "wave"
    assert client.get("/api/checksum").json()["rows"] == 6
    assert client.get("/api/checksum", params={"exclude_run": "bad id"}).status_code == 422


def test_validation_rejects_bad_input(client):
    assert client.post("/api/write", json={"run_id": "", "seq": 1}).status_code == 422
    assert client.post("/api/write", json={"run_id": "x", "seq": -1}).status_code == 422
    assert client.post("/api/write", json={"run_id": "a b", "seq": 1}).status_code == 422
    assert client.get("/api/runs/a%20b/count").status_code == 422


def test_health_endpoints(client, store):
    assert client.get("/healthz").json() == {"status": "ok", "db": "ok", "instance_id": "i-test"}
    store.down = True
    r = client.get("/healthz")
    assert r.status_code == 503
    # livez does not touch the DB, so a DB outage never makes the ASG replace instances
    assert client.get("/livez").status_code == 200


def test_db_outage_returns_503_not_500(client, store):
    store.down = True
    assert client.post("/api/write", json={"run_id": "r", "seq": 1}).status_code == 503
