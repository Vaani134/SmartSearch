from flask import Blueprint, request, jsonify, session, current_app  
from flask_login import login_user, logout_user, current_user, login_required  
from extensions import db, bcrypt, limiter  
from models.user import User  
from services.audit_service import AuditService  
from datetime import datetime  
  
auth_bp = Blueprint('auth', __name__)  
  
@auth_bp.route('/login', methods=['POST'])  
@limiter.limit('5 per minute')  
def login():  
    data = request.get_json()  
  
    if not data or not data.get('email') or not data.get('password'):  
        return jsonify({'error': 'Email and password required'}), 400  
  
    user = User.query.filter_by(email=data['email']).first()  
  
    if not user or not bcrypt.check_password_hash(user.password_hash, data['password']):
        AuditService.log(
            None, 'login_failed', 'auth',
            after_state={'email': data['email']},
            details=f"Failed login attempt for {data['email']}",
            status='failure',
            user_email=data['email'],
        )
        return jsonify({'error': 'Invalid credentials'}), 401  
  
    if not user.is_active:  
        return jsonify({'error': 'Account is disabled'}), 403  
  
    remember = data.get('remember', False)  
    login_user(user, remember=remember)  
  
    if not current_app.config.get('READ_ONLY', False):  
        user.last_login = datetime.utcnow()  
        db.session.commit()  
  
    AuditService.log(
        user.id, 'login', 'auth',
        after_state={'email': user.email},
        details=f"User logged in: {user.email}",
        user_email=user.email,
    )  
  
    return jsonify({  
        'message': 'Login successful',  
        'user': user.to_dict()  
    }), 200  
  
@auth_bp.route('/logout', methods=['POST'])  
@login_required  
def logout():  
    user_id = current_user.id
    user_email = current_user.email
    AuditService.log(
        user_id, 'logout', 'auth',
        details=f"User logged out: {user_email}",
        user_email=user_email,
    )  
    logout_user()  
    session.clear()  
    return jsonify({'message': 'Logout successful'}), 200  
  
@auth_bp.route('/me', methods=['GET'])  
@login_required  
def get_current_user():
    # If bypass mode, current_user may not be set via session — load admin directly
    if not current_user.is_authenticated:
        from models.user import User
        user = User.query.filter_by(role='admin').first()
        if user:
            return jsonify({'user': user.to_dict()}), 200
    return jsonify({'user': current_user.to_dict()}), 200  
  
@auth_bp.route('/register', methods=['POST'])  
def register():  
    if current_app.config.get('READ_ONLY', False):  
        return jsonify({'error': 'Read-only mode: registration disabled'}), 403  
  
    data = request.get_json()  
  
    required_fields = ['email', 'password', 'full_name']  
    if not all(field in data for field in required_fields):  
        return jsonify({'error': 'Missing required fields'}), 400  
  
    if User.query.filter_by(email=data['email']).first():  
        return jsonify({'error': 'Email already exists'}), 409  
  
    password_hash = bcrypt.generate_password_hash(data['password']).decode('utf-8')  
  
    user = User(  
        email=data['email'],  
        password_hash=password_hash,  
        full_name=data['full_name'],  
        role='user'  
    )  
  
    db.session.add(user)  
    db.session.commit()  
  
    AuditService.log(
        user.id, 'register', 'auth',
        after_state={'email': user.email},
        details=f"New account registered: {user.email}",
        user_email=user.email,
    )  
  
    return jsonify({  
        'message': 'Registration successful',  
        'user': user.to_dict()  
    }), 201 
