"""Integration tests for the API, including auth & RBAC."""


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_login_bad_password(client):
    res = client.post(
        "/api/auth/login",
        data={"username": "alexander.verdad@nexora.ph", "password": "wrong"},
    )
    assert res.status_code == 401


def test_me_and_balances(client, employee_headers):
    me = client.get("/api/employees/me", headers=employee_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alexander.verdad@nexora.ph"

    balances = client.get("/api/leave/balances", headers=employee_headers)
    assert balances.status_code == 200
    codes = {b["code"] for b in balances.json()}
    assert "VL" in codes


def test_payroll_self(client, employee_headers):
    res = client.get("/api/payroll/me", headers=employee_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["gross_pay"] == 18000.0
    assert data["net_pay"] > 0


def test_employee_cannot_access_admin(client, employee_headers):
    res = client.get("/api/admin/stats", headers=employee_headers)
    assert res.status_code == 403


def test_admin_dashboard(client, admin_headers):
    res = client.get("/api/admin/stats", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["headcount"] > 0


def test_file_leave_request(client, employee_headers):
    res = client.post(
        "/api/leave/requests",
        headers=employee_headers,
        json={
            "leave_type_code": "VL",
            "start_date": "2099-01-05",
            "end_date": "2099-01-06",
            "reason": "Test trip",
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["status"] == "pending"


def test_requires_auth(client):
    assert client.get("/api/employees/me").status_code == 401
