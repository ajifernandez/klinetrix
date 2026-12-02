"""Tests for clinical templates API."""
from datetime import datetime

from app.models.template import ClinicalTemplate as ClinicalTemplateModel


class TestListTemplates:
    def test_list_templates_empty(self, client, auth_headers):
        """Empty list when no templates exist."""
        resp = client.get("/api/v1/templates/", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_templates_returns_created(self, client, auth_headers, db_session, test_doctor):
        """Returns templates after creation."""
        t = ClinicalTemplateModel(
            name="Template 1",
            description="Test template",
            specialty="Dermatología",
            chief_complaint="Motivo",
            created_at=datetime.utcnow(),
            created_by_id=test_doctor.id,
            clinic_id=test_doctor.clinic_id,
        )
        db_session.add(t)
        db_session.commit()

        resp = client.get("/api/v1/templates/", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "Template 1"

    def test_list_templates_filtered_by_specialty(self, client, auth_headers, db_session, test_doctor):
        """Filtering by specialty returns only matching templates."""
        t1 = ClinicalTemplateModel(
            name="Derma Template",
            specialty="Dermatología",
            chief_complaint="Motivo",
            created_at=datetime.utcnow(),
            created_by_id=test_doctor.id,
            clinic_id=test_doctor.clinic_id,
        )
        t2 = ClinicalTemplateModel(
            name="Cardio Template",
            specialty="Cardiología",
            chief_complaint="Motivo",
            created_at=datetime.utcnow(),
            created_by_id=test_doctor.id,
            clinic_id=test_doctor.clinic_id,
        )
        db_session.add_all([t1, t2])
        db_session.commit()

        resp = client.get(
            "/api/v1/templates/?specialty=Dermatología",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["specialty"] == "Dermatología"

    def test_list_templates_unauthenticated(self, client):
        resp = client.get("/api/v1/templates/")
        assert resp.status_code in (401, 403)


class TestCreateTemplate:
    def test_create_template_success(self, client, auth_headers):
        """Doctor can create a new clinical template."""
        payload = {
            "name": "New Template",
            "description": "A test template",
            "specialty": "Dermatología",
            "chief_complaint": "Default complaint",
        }
        resp = client.post("/api/v1/templates/", headers=auth_headers, json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "New Template"
        assert data["id"] is not None

    def test_create_template_minimal(self, client, auth_headers):
        """Only name is required."""
        resp = client.post("/api/v1/templates/", headers=auth_headers, json={"name": "Minimal"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Minimal"


class TestGetTemplate:
    def test_get_template_success(self, client, auth_headers, db_session, test_doctor):
        t = ClinicalTemplateModel(
            name="Get Me",
            chief_complaint="Test",
            created_at=datetime.utcnow(),
            created_by_id=test_doctor.id,
            clinic_id=test_doctor.clinic_id,
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        resp = client.get(f"/api/v1/templates/{t.id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["name"] == "Get Me"

    def test_get_template_not_found(self, client, auth_headers):
        resp = client.get("/api/v1/templates/99999", headers=auth_headers)
        assert resp.status_code == 404


class TestUpdateTemplate:
    def test_update_template_success(self, client, auth_headers, db_session, test_doctor):
        t = ClinicalTemplateModel(
            name="Original Name",
            chief_complaint="Test",
            created_at=datetime.utcnow(),
            created_by_id=test_doctor.id,
            clinic_id=test_doctor.clinic_id,
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        resp = client.put(
            f"/api/v1/templates/{t.id}",
            headers=auth_headers,
            json={"name": "Updated Name"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Name"


class TestDeleteTemplate:
    def test_delete_template_success(self, client, auth_headers, db_session, test_doctor):
        t = ClinicalTemplateModel(
            name="Delete Me",
            chief_complaint="Test",
            created_at=datetime.utcnow(),
            created_by_id=test_doctor.id,
            clinic_id=test_doctor.clinic_id,
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)

        resp = client.delete(f"/api/v1/templates/{t.id}", headers=auth_headers)
        assert resp.status_code == 200

        resp = client.get(f"/api/v1/templates/{t.id}", headers=auth_headers)
        assert resp.status_code == 404

    def test_delete_nonexistent_template(self, client, auth_headers):
        resp = client.delete("/api/v1/templates/99999", headers=auth_headers)
        assert resp.status_code == 404


class TestSpecialtyProfiles:
    def test_list_specialty_profiles_empty(self, client, auth_headers):
        resp = client.get("/api/v1/templates/specialty-profiles", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == {}

    def test_get_default_profile(self, client, auth_headers):
        """Returns default layout when no specialty profile exists."""
        resp = client.get(
            "/api/v1/templates/specialty-profiles/Dermatología",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_default"] is True
        assert "layout_config" in data
        assert "summary_sections" in data["layout_config"]
        summary_types = {section["type"] for section in data["layout_config"]["summary_sections"]}
        assert "allergies" not in summary_types
        assert "alerts" not in summary_types
        allergy_field = next(
            field for field in data["layout_config"]["note_fields"] if field["field"] == "allergies"
        )
        assert allergy_field["type"] == "textarea"
        assert allergy_field["layout"] == "full"

    def test_save_specialty_profile(self, client, auth_headers):
        """Save a new specialty profile."""
        layout = {
            "summary_sections": [{"type": "alerts", "label": "Alertas"}],
            "note_fields": [{"field": "chief_complaint", "label": "Motivo", "type": "textarea"}],
        }
        resp = client.put(
            "/api/v1/templates/specialty-profiles/Dermatología",
            headers=auth_headers,
            json={"layout_config": layout},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["specialty"] == "Dermatología"
        assert data["layout_config"] == layout

    def test_save_specialty_profile_missing_layout(self, client, auth_headers):
        """Returns 400 when layout_config is missing."""
        resp = client.put(
            "/api/v1/templates/specialty-profiles/Dermatología",
            headers=auth_headers,
            json={"other_field": "value"},
        )
        assert resp.status_code == 400
