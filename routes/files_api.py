import json
from flask import Blueprint, request, jsonify, current_app
from models import db
from models.system import UploadedDocument
from routes import current_user, login_required, validate_csrf
from services.document_service import allowed_file, save_uploaded_file
from services.task_service import create_user_task

files_bp = Blueprint("files", __name__)


@files_bp.route("/api/files", methods=["GET"])
@login_required
def list_files():
    user = current_user()
    docs = UploadedDocument.query.filter_by(user_id=user.id).order_by(UploadedDocument.created_at.desc()).all()
    return jsonify({"documents": [d.to_dict() for d in docs]})


@files_bp.route("/api/files/upload", methods=["POST"])
@login_required
def upload_file():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    if "file" not in request.files:
        return jsonify({"error": "No file part provided."}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "No file selected."}), 400
    if not allowed_file(f.filename):
        return jsonify({"error": "Unsupported file type. Allowed: PDF, DOCX, TXT, PNG, JPG."}), 400

    result = save_uploaded_file(f, current_app.config["UPLOAD_FOLDER"])
    doc = UploadedDocument(
        user_id=user.id,
        original_filename=result["original_filename"],
        stored_filename=result["stored_filename"],
        file_type=result["file_type"],
        file_size_bytes=result["file_size_bytes"],
        extracted_summary=result["summary"],
        extracted_tasks_json=json.dumps(result["proposed_tasks"]),
        extracted_dates_json=json.dumps(result["extracted_dates"]),
    )
    db.session.add(doc)
    db.session.commit()
    return jsonify({"document": doc.to_dict()}), 201


@files_bp.route("/api/files/<int:doc_id>/confirm-tasks", methods=["POST"])
@login_required
def confirm_extracted_tasks(doc_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    doc = UploadedDocument.query.filter_by(user_id=user.id, id=doc_id).first()
    if not doc:
        return jsonify({"error": "Document not found."}), 404

    proposed = json.loads(doc.extracted_tasks_json or "[]")
    created = []
    for item in proposed:
        t = create_user_task(
            user_id=user.id,
            title=item.get("title", "Document Task"),
            priority=item.get("priority", "Medium"),
            estimated_minutes=int(item.get("estimated_minutes") or 45),
            category="Study",
            description=f"Extracted from {doc.original_filename}",
        )
        created.append(t.to_dict())

    doc.confirmed_to_calendar = True
    db.session.commit()
    return jsonify({"created_count": len(created), "tasks": created})
