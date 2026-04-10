from flask import request, current_app
from models.audit_log import AuditLog
from extensions import db


class AuditService:
    @staticmethod
    def log(user_id, action, module,
            before_state=None, after_state=None,
            details=None, status='success', user_email=None):
        """
        Write an audit log entry.

        Args:
            user_id:      ID of the acting user (None for anonymous/system)
            action:       Short action key, e.g. 'login', 'search', 'zip_download'
            module:       System area, e.g. 'auth', 'search', 'download', 'users'
            before_state: JSON-serialisable dict of state before the action
            after_state:  JSON-serialisable dict of state after the action
            details:      Human-readable description shown in the UI
            status:       'success' or 'failure'
            user_email:   Email to store directly (avoids a JOIN on every list query)
        """
        if current_app.config.get('READ_ONLY', False):
            return None
        try:
            # Resolve email if not supplied
            if user_email is None and user_id is not None:
                try:
                    from models.user import User
                    u = User.query.get(user_id)
                    user_email = u.email if u else None
                except Exception:
                    pass

            audit_log = AuditLog(
                user_id=user_id,
                user_email=user_email,
                action=action,
                module=module,
                details=details,
                status=status,
                before_state=before_state,
                after_state=after_state,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent'),
            )
            db.session.add(audit_log)
            db.session.commit()
            return audit_log
        except Exception as e:
            db.session.rollback()
            print(f'Audit log error: {str(e)}')
            return None
