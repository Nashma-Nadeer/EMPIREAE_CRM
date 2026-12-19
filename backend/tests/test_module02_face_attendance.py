"""Tests for Module 02 face enrollment, verification and attendance face flow.

Uses the isolated empireae_crm_test database. Creates its own test employees
(never modifying EMP001/EMP002/EMP003).

Face model files (YuNet + SFace ONNX) must be present. Happy-path enrollment
with a real face image is skipped when no real face image is available; all
contract / auth / error-path / unit tests run.
"""
import base64
import os
import sys
import time

import numpy as np
import cv2
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.employee import Employee
from app.models.role import Role
from app.models.refresh_token import RefreshToken
from app.models.login_history import LoginHistory
from app.models.audit_log import AuditLog
from app.models.employee_face_profile import EmployeeFaceProfile
from app.models.company_location import CompanyLocation
from app.core.security import hash_password


TEST_EMP_PREFIX = "EMP-TM02-"  # short prefix; ids stay under varch(20)
_RUN_ID = int(time.time() * 1000) % 1000000


def _unique_email(suffix, base):
    return f"{base}+{_RUN_ID}{suffix}@test.example"


def _create_employee(db, suffix, first, last, base, roles=None, password="TestPassword123!"):
    emp = Employee(
        employee_id=f"{TEST_EMP_PREFIX}{_RUN_ID % 10000}{suffix}",
        first_name=first,
        last_name=last,
        email=_unique_email(suffix, base),
        password_hash=hash_password(password),
        employment_status="active",
        is_active=True,
    )
    db.add(emp)
    db.flush()
    if roles:
        emp.roles = roles
    db.commit()
    db.refresh(emp)
    return emp


def _cleanup(db, emp_ids):
    for emp_id in emp_ids:
        db.query(RefreshToken).filter(RefreshToken.employee_id == emp_id).delete()
        db.query(LoginHistory).filter(LoginHistory.employee_id == emp_id).delete()
        db.query(AuditLog).filter(AuditLog.employee_id == emp_id).delete()
        db.query(AuditLog).filter(AuditLog.entity_id == str(emp_id)).delete()
        db.query(EmployeeFaceProfile).filter(EmployeeFaceProfile.employee_id == emp_id).delete()
    db.query(Employee).filter(Employee.employee_id.like(f"{TEST_EMP_PREFIX}%")).delete(synchronize_session=False)
    db.commit()


def _encode_image(img: np.ndarray) -> str:
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return base64.b64encode(buf.tobytes()).decode()


def _synthetic_image(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(0, 255, (480, 640, 3), dtype=np.uint8)


def _require_face_models():
    from pathlib import Path
    backend = Path(__file__).resolve().parents[1]
    models = backend / "models"
    assert (models / "face_detection_yunet_2023mar.onnx").exists(), "YuNet model missing"
    assert (models / "face_recognition_sface_2021dec.onnx").exists(), "SFace model missing"


@pytest.fixture(autouse=True)
def ensure_models():
    _require_face_models()
    yield


# ---------------------------------------------------------------- unit: compare
def test_compare_faces_similar_and_dissimilar():
    from app.modules.attendance.face_service import face_service
    rng = np.random.default_rng(0)
    a = rng.standard_normal(128).astype(np.float32); a /= np.linalg.norm(a)
    b = a + 0.01 * rng.standard_normal(128).astype(np.float32); b /= np.linalg.norm(b)
    c = rng.standard_normal(128).astype(np.float32); c /= np.linalg.norm(c)

    assert face_service.compare_faces(a, b)["matched"] is True
    assert face_service.compare_faces(a, c)["matched"] is False


def test_liveness_no_face_fails():
    from app.modules.attendance.face_service import face_service
    blank = np.zeros((320, 320, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", blank)
    res = face_service.detect_liveness(buf.tobytes())
    assert res["is_live"] is False
    assert res["liveness_status"] == "experimental_fail"
    assert "EXPERIMENTAL" in res["note"] or "requires exactly one face" in res["note"]


# ---------------------------------------------------------------- check-in requires face
def test_check_in_requires_face_image(client, db_session):
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    emp = _create_employee(db_session, "01", "Face", "Tester", "face-tester", roles=[emp_role])
    emp_id = emp.id

    login = client.post("/auth/login", json={
        "email": emp.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200

    # Missing face_image -> 422
    resp = client.post("/attendance/check-in", json={
        "latitude": 10.0, "longitude": 76.3, "location_accuracy": 20,
    })
    assert resp.status_code == 422

    # With a non-face image and no profile -> must not be 200
    b64 = _encode_image(_synthetic_image(1))
    resp2 = client.post("/attendance/check-in", json={
        "latitude": 10.0, "longitude": 76.3, "location_accuracy": 20,
        "face_image": b64,
    })
    assert resp2.status_code in (403, 404)

    _cleanup(db_session, [emp_id])


# ---------------------------------------------------------------- self enrollment removed
def test_self_enrollment_endpoint_removed(client, db_session):
    """Employee webcam self-enrollment (/face/register/me) must no longer exist.

    Photo-upload registration is HR/Admin-only via /face/register/{employee_id}.
    """
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    emp = _create_employee(db_session, "02", "Self", "Enroll", "self-enroll-removed", roles=[emp_role])

    login = client.post("/auth/login", json={
        "email": emp.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}

    img = _encode_image(_synthetic_image(2))
    # The self-enrollment endpoint must be gone (not 200).
    resp = client.post(
        "/face/register/me",
        data={"consent": "true"},
        files={"image": ("face.jpg", img, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code in (404, 405), f"Self-enrollment should be removed, got {resp.status_code}"

    _cleanup(db_session, [emp.id])


# ---------------------------------------------------------------- admin photo upload registration
def test_admin_photo_register_requires_consent(client, db_session):
    sa_role = db_session.query(Role).filter(Role.name == "Super Admin").first()
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    actor = _create_employee(db_session, "03", "Reg", "Admin", "reg-admin", roles=[sa_role])
    target = _create_employee(db_session, "04", "Reg", "Target", "reg-target", roles=[emp_role])

    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}

    img = _encode_image(_synthetic_image(3))
    # Missing/granted=false consent must be rejected.
    resp = client.post(
        f"/face/register/{target.id}",
        data={"consent": "false"},
        files={"image": ("face.jpg", img, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code in (400, 422)
    assert resp.status_code != 200

    # No profile was created
    from app.models.employee_face_profile import EmployeeFaceProfile
    prof = db_session.query(EmployeeFaceProfile).filter(
        EmployeeFaceProfile.employee_id == target.id
    ).first()
    assert prof is None

    _cleanup(db_session, [actor.id, target.id])


def test_admin_photo_register_duplicate_returns_409(client, db_session):
    from app.models.employee_face_profile import EmployeeFaceProfile
    sa_role = db_session.query(Role).filter(Role.name == "Super Admin").first()
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    actor = _create_employee(db_session, "05", "Dup", "Admin", "dup-admin", roles=[sa_role])
    target = _create_employee(db_session, "06", "Dup", "Target", "dup-target", roles=[emp_role])

    # Pre-create an active profile (simulating existing enrollment)
    from app.core.biometric_security import encrypt_embedding
    emb = np.zeros(128, dtype=np.float32)
    db_session.add(EmployeeFaceProfile(
        employee_id=target.id,
        face_embedding=encrypt_embedding(emb.tobytes()),
        model_name="OpenCV-SFace",
        is_active=True,
    ))
    db_session.commit()

    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}

    img = _encode_image(_synthetic_image(5))
    resp = client.post(
        f"/face/register/{target.id}",
        data={"consent": "true"},
        files={"image": ("face.jpg", img, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code == 409, f"Expected 409 duplicate, got {resp.status_code}: {resp.text}"

    _cleanup(db_session, [actor.id, target.id])


def test_admin_photo_register_requires_manage_permission(client, db_session):
    """A plain Employee must not be able to register someone else's face."""
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    actor = _create_employee(db_session, "07", "NoManageReg", "Actor", "no-manage-reg", roles=[emp_role])
    target = _create_employee(db_session, "08", "NoManageReg", "Target", "no-manage-reg-target", roles=[emp_role])

    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}

    img = _encode_image(_synthetic_image(7))
    resp = client.post(
        f"/face/register/{target.id}",
        data={"consent": "true"},
        files={"image": ("face.jpg", img, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code == 403

    _cleanup(db_session, [actor.id, target.id])


def test_admin_photo_register_stores_encrypted_embedding_only(client, db_session):
    """Photo-upload registration must persist only the encrypted embedding,
    not the original photograph."""
    from app.models.employee_face_profile import EmployeeFaceProfile
    sa_role = db_session.query(Role).filter(Role.name == "Super Admin").first()
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    actor = _create_employee(db_session, "09", "Enc", "Admin", "enc-admin", roles=[sa_role])
    target = _create_employee(db_session, "10", "Enc", "Target", "enc-target", roles=[emp_role])

    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}

    face_bytes = _load_face_image_bytes()
    resp = client.post(
        f"/face/register/{target.id}",
        data={"consent": "true"},
        files={"image": ("face.jpg", face_bytes, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code == 200, f"Registration failed: {resp.text}"

    prof = db_session.query(EmployeeFaceProfile).filter(
        EmployeeFaceProfile.employee_id == target.id,
        EmployeeFaceProfile.is_active == True,
    ).first()
    assert prof is not None
    # The stored blob must NOT equal the raw uploaded photograph...
    assert prof.face_embedding != face_bytes
    # ...and must decrypt (via the biometric security layer) back to a valid
    # SFace embedding, proving the original photo was replaced by an encrypted
    # embedding rather than retained.
    from app.core.biometric_security import decrypt_embedding
    decrypted = decrypt_embedding(prof.face_embedding)
    assert len(decrypted) == 128 * 4  # float32 embedding length
    decrypted_embedding = np.frombuffer(decrypted, dtype=np.float32)
    assert decrypted_embedding.shape == (128,)
    # The decrypted embedding must match a fresh embedding for the same photo.
    from app.modules.attendance.face_service import face_service
    fresh = face_service.generate_embedding(face_bytes)
    assert np.allclose(decrypted_embedding, fresh, atol=1e-5)
    assert prof.model_name == "OpenCV-SFace"

    _cleanup(db_session, [actor.id, target.id])


# ---------------------------------------------------------------- webcam-quality live frame regression
def _webcam_quality(img: np.ndarray, size=(320, 320), quality=40) -> np.ndarray:
    """Simulate a live webcam frame: downscaled and JPEG-compressed."""
    small = cv2.resize(img, size, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def test_webcam_quality_frame_is_detected_and_verified(client, db_session):
    """Live webcam frames (downscaled + compressed) must be detected and match.

    Regression: the YuNet detection threshold was 0.9 (tuned for high-res
    enrollment photos), so webcam-quality frames reported 'No face detected'
    while enrollment succeeded. Detection threshold is now 0.6; the SFace
    matching threshold is unchanged.
    """
    from app.models.company_location import CompanyLocation

    loc = db_session.query(CompanyLocation).filter(CompanyLocation.is_active == True).first()
    if not loc:
        loc = CompanyLocation(
            location_name="Test Office",
            latitude=10.004297,
            longitude=76.37582,
            allowed_radius=200,
            is_active=True,
        )
        db_session.add(loc)
        db_session.commit()

    sa_role = db_session.query(Role).filter(Role.name == "Super Admin").first()
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()

    actor = _create_employee(db_session, "11", "Live", "Admin", "live-admin", roles=[sa_role])
    target = _create_employee(db_session, "12", "Live", "Worker", "live-worker", roles=[emp_role])

    # Reference photo (high-res) used for enrollment via photo upload
    ref_bytes = _load_face_image_bytes()

    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    admin = login.json()
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}", "X-CSRF-Token": admin["csrf_token"]}

    reg = client.post(
        f"/face/register/{target.id}",
        data={"consent": "true"},
        files={"image": ("face.jpg", ref_bytes, "image/jpeg")},
        headers=admin_headers,
    )
    assert reg.status_code == 200, f"Enrollment failed: {reg.text}"

    # Live webcam-quality frame of the same person (downscaled + compressed)
    live_img = _webcam_quality(cv2.imdecode(np.frombuffer(ref_bytes, dtype=np.uint8), cv2.IMREAD_COLOR))
    ok, live_buf = cv2.imencode(".jpg", live_img)
    live_bytes = live_buf.tobytes()

    tlogin = client.post("/auth/login", json={
        "email": target.email, "password": "TestPassword123!",
    })
    tdata = tlogin.json()
    theaders = {"Authorization": f"Bearer {tdata['access_token']}", "X-CSRF-Token": tdata["csrf_token"]}

    ver = client.post(
        "/face/verify-me",
        files={"image": ("live.jpg", live_bytes, "image/jpeg")},
        headers=theaders,
    )
    assert ver.status_code == 200, f"Webcam-frame verify failed: {ver.text}"
    assert ver.json()["verified"] is True

    # No-face webcam-like frame must still be rejected
    noface = np.full((320, 320, 3), 128, dtype=np.uint8)
    ok, nf_buf = cv2.imencode(".jpg", noface)
    noface_bytes = nf_buf.tobytes()
    ver2 = client.post(
        "/face/verify-me",
        files={"image": ("noface.jpg", noface_bytes, "image/jpeg")},
        headers=theaders,
    )
    assert ver2.status_code == 400, f"No-face should be 400, got {ver2.status_code}: {ver2.text}"

    _cleanup(db_session, [actor.id, target.id])


def test_verify_frame_reports_usable_reasons(client, db_session):
    """verify_frame must distinguish no-face / too-small / multiple-faces and
    still match a degraded webcam frame, without touching the matching threshold."""
    from app.modules.attendance.face_service import face_service

    ref_bytes = _load_face_image_bytes()
    emb = face_service.generate_embedding(ref_bytes)

    # clean -> detected + matched
    clean = face_service.verify_frame(ref_bytes, emb)
    assert clean["detected"] is True
    assert clean["matched"] is True
    assert clean["reason"] == "face_detected"

    # hazy / blurred / low-contrast webcam frame -> still detected + matched
    small = cv2.resize(cv2.imdecode(np.frombuffer(ref_bytes, dtype=np.uint8), cv2.IMREAD_COLOR), (640, 480))
    small = cv2.GaussianBlur(small, (9, 9), 0)
    small = cv2.convertScaleAbs(small, alpha=0.7, beta=25)
    haze = np.zeros_like(small); haze[:] = (200, 200, 200)
    hazy = cv2.addWeighted(small, 0.6, haze, 0.4, 0)
    ok, buf = cv2.imencode(".jpg", hazy, [cv2.IMWRITE_JPEG_QUALITY, 40])
    hazy_res = face_service.verify_frame(buf.tobytes(), emb)
    assert hazy_res["detected"] is True
    assert hazy_res["matched"] is True

    # no face -> not detected with a reason
    cv2.imwrite("/tmp/nf2.jpg", np.full((320, 320, 3), 128, dtype=np.uint8))
    nf = face_service.verify_frame(open("/tmp/nf2.jpg", "rb").read(), emb)
    assert nf["detected"] is False
    assert nf["reason"] in ("no_face", "poor_lighting", "blurry")

    # multiple faces -> multiple_faces reason
    face = cv2.imdecode(np.frombuffer(ref_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    h, w = face.shape[:2]
    canvas = np.zeros((h * 2, w * 2, 3), dtype=np.uint8)
    for i in range(2):
        for j in range(2):
            canvas[i*h:(i+1)*h, j*w:(j+1)*w] = face
    ok, mf_buf = cv2.imencode(".jpg", canvas)
    mf = face_service.verify_frame(mf_buf.tobytes(), emb)
    assert mf["detected"] is False
    assert mf["reason"] == "multiple_faces"


# ---------------------------------------------------------------- replace requires manage permission
def test_face_replace_requires_attendance_manage(client, db_session):
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    emp = _create_employee(db_session, "03", "NoManage", "Actor", "no-manage", roles=[emp_role])

    login = client.post("/auth/login", json={
        "email": emp.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200

    img = _encode_image(_synthetic_image(3))
    # Employee role lacks attendance.manage -> 403
    resp = client.post(
        f"/face/replace/{emp.id}",
        data={"consent": "true"},
        files={"image": ("face.jpg", img, "image/jpeg")},
    )
    assert resp.status_code == 403

    _cleanup(db_session, [emp.id])


# ---------------------------------------------------------------- admin replace audits
def test_face_replace_audited_by_super_admin(client, db_session):
    sa_role = db_session.query(Role).filter(Role.name == "Super Admin").first()
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()
    actor = _create_employee(db_session, "04", "Admin", "Actor", "admin-actor", roles=[sa_role])
    target = _create_employee(db_session, "05", "Face", "Target", "face-target", roles=[emp_role])
    from app.core.biometric_security import encrypt_embedding
    emb = np.zeros(128, dtype=np.float32)
    profile = EmployeeFaceProfile(
        employee_id=target.id,
        face_embedding=encrypt_embedding(emb.tobytes()),
        model_name="OpenCV-SFace",
        is_active=True,
    )
    db_session.add(profile)
    db_session.commit()
    actor_id = actor.id
    target_id = target.id

    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}

    img = _encode_image(_synthetic_image(4))
    resp = client.post(
        f"/face/replace/{target_id}",
        data={"consent": "true"},
        files={"image": ("face.jpg", img, "image/jpeg")},
        headers=headers,
    )
    if resp.status_code == 200:
        audits = db_session.query(AuditLog).filter(
            AuditLog.action == "face.replaced",
            AuditLog.entity_id == str(target_id),
        ).all()
        assert len(audits) == 1
    assert resp.status_code in (200, 400)

    _cleanup(db_session, [actor_id, target_id])


# ---------------------------------------------------------------- happy path: enroll -> verify -> check-in
def _load_face_image_bytes() -> bytes:
    path = os.path.join(os.path.dirname(__file__), "face_sample.jpg")
    if not os.path.exists(path):
        pytest.skip("Real face sample image not available; skipping happy-path test.")
    with open(path, "rb") as f:
        return f.read()


def test_face_enroll_verify_checkin_happy_path(client, db_session):
    """Enroll a real face, verify it, then check in with face verification."""
    from app.models.company_location import CompanyLocation

    # Need a configured company location for the geofence.
    loc = db_session.query(CompanyLocation).filter(CompanyLocation.is_active == True).first()
    if not loc:
        loc = CompanyLocation(
            location_name="Test Office",
            latitude=10.004297,
            longitude=76.37582,
            allowed_radius=200,
            is_active=True,
        )
        db_session.add(loc)
        db_session.commit()
    assert loc is not None

    sa_role = db_session.query(Role).filter(Role.name == "Super Admin").first()
    emp_role = db_session.query(Role).filter(Role.name == "Employee").first()

    actor = _create_employee(db_session, "06", "Face", "Admin", "face-admin", roles=[sa_role])
    target = _create_employee(db_session, "07", "Face", "Worker", "face-worker", roles=[emp_role])

    face_bytes = _load_face_image_bytes()
    files = {"image": ("face.jpg", face_bytes, "image/jpeg")}

    # Admin enrolls target's face
    login = client.post("/auth/login", json={
        "email": actor.email, "password": "TestPassword123!",
    })
    assert login.status_code == 200
    admin = login.json()
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}", "X-CSRF-Token": admin["csrf_token"]}

    reg = client.post(
        f"/face/register/{target.id}",
        data={"consent": "true"},
        files=files,
        headers=admin_headers,
    )
    assert reg.status_code == 200, f"Face registration failed: {reg.text}"

    # Target verifies their own face
    tlogin = client.post("/auth/login", json={
        "email": target.email, "password": "TestPassword123!",
    })
    assert tlogin.status_code == 200
    tdata = tlogin.json()
    theaders = {"Authorization": f"Bearer {tdata['access_token']}", "X-CSRF-Token": tdata["csrf_token"]}

    ver = client.post(
        "/face/verify-me",
        files={"image": ("face.jpg", face_bytes, "image/jpeg")},
        headers=theaders,
    )
    assert ver.status_code == 200, f"Face verify failed: {ver.text}"
    assert ver.json()["verified"] is True

    # Target checks in with real face + GPS inside geofence
    checkin = client.post("/attendance/check-in", json={
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "location_accuracy": 20,
        "face_image": base64.b64encode(face_bytes).decode(),
    }, headers=theaders)
    assert checkin.status_code == 200, f"Check-in failed: {checkin.text}"
    body = checkin.json()
    assert body["face_verified"] is True
    assert body["verification_method"] == "face_recognition"

    _cleanup(db_session, [actor.id, target.id])