from extensions import db
from datetime import datetime


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    user_email = db.Column(db.String(255), nullable=True)   # denormalized for fast display
    action = db.Column(db.String(100), nullable=False, index=True)
    module = db.Column(db.String(100), nullable=False, index=True)
    details = db.Column(db.Text, nullable=True)             # human-readable description
    status = db.Column(db.String(20), nullable=False, default='success', index=True)  # success | failure
    before_state = db.Column(db.JSON)
    after_state = db.Column(db.JSON)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_email': self.user_email or (self.user.email if self.user else None),
            'action': self.action,
            'module': self.module,
            'details': self.details,
            'status': self.status,
            'before_state': self.before_state,
            'after_state': self.after_state,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
