from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from models.audit_log import AuditLog
from datetime import datetime

audit_bp = Blueprint('audit', __name__)


@audit_bp.route('/logs', methods=['GET'])
@login_required
def get_audit_logs():
    # Admins see all logs; regular users see only their own
    if current_user.role == 'admin':
        query = AuditLog.query
    else:
        query = AuditLog.query.filter_by(user_id=current_user.id)

    # --- filters ---
    module = request.args.get('module', '').strip()
    if module:
        query = query.filter_by(module=module)

    action = request.args.get('action', '').strip()
    if action:
        query = query.filter(AuditLog.action.ilike(f'%{action}%'))

    status = request.args.get('status', '').strip()
    if status in ('success', 'failure'):
        query = query.filter_by(status=status)

    user_id = request.args.get('user_id', '').strip()
    if user_id and current_user.role == 'admin':
        try:
            query = query.filter_by(user_id=int(user_id))
        except ValueError:
            pass

    # email search (admin only)
    user_email = request.args.get('user_email', '').strip()
    if user_email and current_user.role == 'admin':
        query = query.filter(AuditLog.user_email.ilike(f'%{user_email}%'))

    start_date = request.args.get('start_date', '').strip()
    if start_date:
        try:
            query = query.filter(AuditLog.created_at >= datetime.fromisoformat(start_date))
        except ValueError:
            pass

    end_date = request.args.get('end_date', '').strip()
    if end_date:
        try:
            query = query.filter(AuditLog.created_at <= datetime.fromisoformat(end_date))
        except ValueError:
            pass

    # --- pagination ---
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)

    pagination = query.order_by(AuditLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'logs': [log.to_dict() for log in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages,
    }), 200
