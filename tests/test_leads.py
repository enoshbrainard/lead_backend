import pytest
from httpx import AsyncClient
from app.models.lead import LeadStatus
from app.models.user import UserRole

# Use standard pytest-asyncio marker or let anyio handle it
pytestmark = pytest.mark.asyncio

async def test_public_capture_lead(client: AsyncClient):
    payload = {
        "first_name": "John",
        "last_name": "Doe",
        "email": "johndoe@example.com",
        "phone": "+1234567890",
        "company": "Acme Corp",
        "estimated_value": 15000.0,
        "initial_note": "Interested in sales consulting services."
    }
    response = await client.post("/api/leads", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["first_name"] == "John"
    assert data["last_name"] == "Doe"
    assert data["status"] == "new"
    assert data["estimated_value"] == 15000.0
    assert len(data["notes"]) == 1
    assert data["notes"][0]["content"] == "Interested in sales consulting services."
    assert len(data["activity_trail"]) >= 1

async def test_auth_flows_and_roles(client: AsyncClient):
    # 1. Create first user (Admin bootstrapping allowed)
    admin_payload = {
        "username": "admin_tester",
        "email": "admin_test@lead.com",
        "password": "testpassword123",
        "role": "admin"
    }
    resp = await client.post("/api/auth/register", json=admin_payload)
    assert resp.status_code == 201
    
    # Login as Admin
    login_resp = await client.post(
        "/api/auth/login",
        data={"username": "admin_tester", "password": "testpassword123"}
    )
    assert login_resp.status_code == 200
    admin_token = login_resp.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 2. Admin creates a Member user
    member_payload = {
        "username": "member_tester",
        "email": "member_test@lead.com",
        "password": "testpassword123",
        "role": "member"
    }
    resp = await client.post("/api/auth/create-member", json=member_payload, headers=admin_headers)
    assert resp.status_code == 201
    
    # Login as Member
    login_resp = await client.post(
        "/api/auth/login",
        data={"username": "member_tester", "password": "testpassword123"}
    )
    assert login_resp.status_code == 200
    member_token = login_resp.json()["access_token"]
    member_headers = {"Authorization": f"Bearer {member_token}"}

    # 3. Create a lead to test roles on (via public form)
    lead_resp = await client.post("/api/leads", json={
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "janesmith@example.com"
    })
    lead_id = lead_resp.json()["id"]

    # 4. Member tries to assign the lead (should be 403 Forbidden)
    assign_resp = await client.patch(
        f"/api/leads/{lead_id}",
        json={"assigned_to": "some_user_id"},
        headers=member_headers
    )
    assert assign_resp.status_code == 403

    # 5. Member updates the status (should succeed)
    status_resp = await client.patch(
        f"/api/leads/{lead_id}",
        json={"status": "contacted"},
        headers=member_headers
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "contacted"
    assert len(status_resp.json()["activity_trail"]) >= 2  # Created + Status change

    # 6. Admin assigns lead to the member
    member_id = resp.json()["id"]
    assign_resp = await client.patch(
        f"/api/leads/{lead_id}",
        json={"assigned_to": member_id},
        headers=admin_headers
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["assigned_to"] == member_id

    # 7. Member adds a note
    note_resp = await client.post(
        f"/api/leads/{lead_id}/notes?note_content=Spoke on phone, very interested",
        headers=member_headers
    )
    assert note_resp.status_code == 200
    assert len(note_resp.json()["notes"]) == 1
    assert note_resp.json()["notes"][0]["content"] == "Spoke on phone, very interested"

    # 8. Member tries to delete lead (should be 403 Forbidden)
    delete_resp = await client.delete(f"/api/leads/{lead_id}", headers=member_headers)
    assert delete_resp.status_code == 403

    # 9. Admin deletes lead (should succeed)
    delete_resp = await client.delete(f"/api/leads/{lead_id}", headers=admin_headers)
    assert delete_resp.status_code == 204
