from fastapi.testclient import TestClient


def test_cross_tenant_isolation(client: TestClient, two_tenants: dict):
    alice = two_tenants["alice_headers"]
    charlie = two_tenants["charlie_headers"]

    # Alpha Admin creates a project and a task
    proj_res = client.post(
        "/projects",
        headers=alice,
        json={"name": "Alpha Secret Roadmap", "description": "Internal only"},
    )
    assert proj_res.status_code == 201
    alpha_project_id = proj_res.json()["id"]

    task_res = client.post(
        "/tasks",
        headers=alice,
        json={
            "title": "Alpha Confidential Task",
            "project_id": alpha_project_id,
            "assigned_to_name": "Bob",
            "priority": "high",
        },
    )
    assert task_res.status_code == 201
    alpha_task_id = task_res.json()["id"]

    # Beta Admin (Charlie) must see zero Alpha users, projects, or tasks
    beta_users = client.get("/users", headers=charlie).json()
    assert len(beta_users) == 1
    assert beta_users[0]["full_name"] == "Charlie"

    assert client.get("/projects", headers=charlie).json() == []
    assert client.get("/tasks", headers=charlie).json() == []

    # Beta Admin cannot modify Alpha's IDs even if guessed
    assert (
        client.patch(
            f"/projects/{alpha_project_id}",
            headers=charlie,
            json={"status": "archived"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/tasks/{alpha_task_id}",
            headers=charlie,
            json={"status": "done"},
        ).status_code
        == 404
    )


def test_rbac_and_name_based_task_assignment(client: TestClient, two_tenants: dict):
    alice = two_tenants["alice_headers"]
    bob = two_tenants["bob_headers"]
    bob_id = two_tenants["bob_id"]

    proj = client.post(
        "/projects", headers=alice, json={"name": "Platform Core"}
    ).json()

    # Regular member (Bob) cannot create projects or tasks
    assert (
        client.post(
            "/projects", headers=bob, json={"name": "Unauthorized Project"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/tasks",
            headers=bob,
            json={"title": "Unauthorized Task", "project_id": proj["id"]},
        ).status_code
        == 403
    )

    # Admin assigns one task to Bob by name and one to Alice
    bob_task = client.post(
        "/tasks",
        headers=alice,
        json={
            "title": "Bob Assigned Task",
            "project_id": proj["id"],
            "assigned_to_name": "bob",  # case-insensitive lookup
            "priority": "high",
        },
    )
    assert bob_task.status_code == 201
    assert bob_task.json()["assigned_to"] == bob_id

    alice_task = client.post(
        "/tasks",
        headers=alice,
        json={
            "title": "Alice Admin Task",
            "project_id": proj["id"],
            "assigned_to_name": "Alice",
        },
    )
    assert alice_task.status_code == 201

    # Bob sees only his assigned task; Alice sees both
    bob_visible = client.get("/tasks", headers=bob).json()
    assert len(bob_visible) == 1
    assert bob_visible[0]["title"] == "Bob Assigned Task"

    alice_visible = client.get("/tasks", headers=alice).json()
    assert len(alice_visible) == 2


def test_partial_updates_and_object_level_auth(client: TestClient, two_tenants: dict):
    alice = two_tenants["alice_headers"]
    bob = two_tenants["bob_headers"]

    proj = client.post("/projects", headers=alice, json={"name": "API v2"}).json()
    bob_task = client.post(
        "/tasks",
        headers=alice,
        json={
            "title": "Implement Caching",
            "project_id": proj["id"],
            "assigned_to_name": "Bob",
            "priority": "high",
        },
    ).json()
    alice_task = client.post(
        "/tasks",
        headers=alice,
        json={
            "title": "Security Audit",
            "project_id": proj["id"],
            "assigned_to_name": "Alice",
        },
    ).json()

    # Bob can transition his own task's status
    status_res = client.patch(
        f"/tasks/{bob_task['id']}",
        headers=bob,
        json={"status": "in_progress"},
    )
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "in_progress"
    assert status_res.json()["priority"] == "high"  # untouched field preserved

    # Bob cannot change priority or edit Alice's task
    assert (
        client.patch(
            f"/tasks/{bob_task['id']}",
            headers=bob,
            json={"priority": "low"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/tasks/{alice_task['id']}",
            headers=bob,
            json={"status": "done"},
        ).status_code
        == 403
    )

    # Admin can explicitly unassign via null
    unassign_res = client.patch(
        f"/tasks/{bob_task['id']}",
        headers=alice,
        json={"assigned_to_name": None},
    )
    assert unassign_res.status_code == 200
    assert unassign_res.json()["assigned_to"] is None


def test_soft_delete_and_instant_jwt_lockout(client: TestClient, two_tenants: dict):
    alice = two_tenants["alice_headers"]
    bob = two_tenants["bob_headers"]
    bob_id = two_tenants["bob_id"]

    # Bob's token works before deactivation
    assert client.get("/tasks", headers=bob).status_code == 200

    # Admin soft-deletes Bob
    del_res = client.delete(f"/users/{bob_id}", headers=alice)
    assert del_res.status_code == 200
    assert del_res.json()["is_active"] is False

    # Bob's existing unexpired JWT is immediately rejected
    assert client.get("/tasks", headers=bob).status_code == 401


def test_filtering_and_pagination(client: TestClient, two_tenants: dict):
    alice = two_tenants["alice_headers"]

    p1 = client.post("/projects", headers=alice, json={"name": "Alpha Service"}).json()
    p2 = client.post("/projects", headers=alice, json={"name": "Legacy Portal"}).json()
    client.patch(f"/projects/{p2['id']}", headers=alice, json={"status": "archived"})

    archived = client.get("/projects?status=archived", headers=alice).json()
    assert len(archived) == 1
    assert archived[0]["name"] == "Legacy Portal"

    for title, priority in [
        ("Setup Docker", "low"),
        ("Write Pytest Suite", "high"),
        ("Configure Indexes", "high"),
    ]:
        client.post(
            "/tasks",
            headers=alice,
            json={"title": title, "project_id": p1["id"], "priority": priority},
        )

    high_tasks = client.get("/tasks?priority=high", headers=alice).json()
    assert len(high_tasks) == 2

    searched = client.get("/tasks?search=pytest", headers=alice).json()
    assert len(searched) == 1
    assert searched[0]["title"] == "Write Pytest Suite"

    paginated = client.get("/tasks?limit=1&offset=1", headers=alice).json()
    assert len(paginated) == 1
    assert paginated[0]["title"] == "Write Pytest Suite"