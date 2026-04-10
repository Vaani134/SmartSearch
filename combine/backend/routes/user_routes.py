from flask import Blueprint, request, jsonify, current_app  
from flask_login import login_required, current_user  
from extensions import db, bcrypt  
from models.user import User  
from services.audit_service import AuditService  
from services.rbac_service import admin_required  
  
user_bp = Blueprint('users', __name__)  
 
@user_bp.route('', methods=['GET'])  
@login_required  
@admin_required  
def get_users():  
    users = User.query.all()  
    return jsonify({'users': [user.to_dict() for user in users]}), 200  
  
@user_bp.route('/<int:user_id>', methods=['GET'])  
@login_required  
def get_user(user_id):  
    if current_user.role != 'admin' and current_user.id != user_id:  
        return jsonify({'error': 'Insufficient permissions'}), 403  
  
    user = User.query.get_or_404(user_id)  
    return jsonify({'user': user.to_dict()}), 200  
 
@user_bp.route('', methods=['POST'])  
@login_required  
@admin_required  
def create_user():  
    if current_app.config.get('READ_ONLY', False):  
        return jsonify({'error': 'Read-only mode: user creation disabled'}), 403  
  
    data = request.get_json()  
  
    required_fields = ['email', 'password', 'full_name', 'role']  
    if not all(field in data for field in required_fields):  
        return jsonify({'error': 'Missing required fields'}), 400  
  
    if User.query.filter_by(email=data['email']).first():  
        return jsonify({'error': 'Email already exists'}), 409  
  
    if data['role'] not in ['admin', 'user']:  
        return jsonify({'error': 'Invalid role'}), 400  
  
    password_hash = bcrypt.generate_password_hash(data['password']).decode('utf-8')  
  
    user = User(  
        email=data['email'],  
        password_hash=password_hash,  
        full_name=data['full_name'],  
        role=data['role'],  
        is_active=data.get('is_active', True)  
    )  
  
    db.session.add(user)  
    db.session.commit()  
  
    AuditService.log(
        current_user.id,
        'create_user',
        'users',
        after_state=user.to_dict(),
        details=f'Created user: {user.email} (role: {user.role})',
        user_email=current_user.email,
    )  
  
    return jsonify({  
        'message': 'User created successfully',  
        'user': user.to_dict()  
    }), 201  
 
@user_bp.route('/<int:user_id>', methods=['PUT'])  
@login_required  
@admin_required  
def update_user(user_id):  
    if current_app.config.get('READ_ONLY', False):  
        return jsonify({'error': 'Read-only mode: user update disabled'}), 403  
  
    user = User.query.get_or_404(user_id)  
    before_state = user.to_dict()  
  
    data = request.get_json()  
  
    if 'email' in data:  
        existing = User.query.filter_by(email=data['email']).first()  
        if existing and existing.id != user_id:  
            return jsonify({'error': 'Email already exists'}), 409  
        user.email = data['email']  
  
    if 'full_name' in data:  
        user.full_name = data['full_name']  
  
    if 'role' in data:  
        if data['role'] not in ['admin', 'user']:  
            return jsonify({'error': 'Invalid role'}), 400  
        user.role = data['role']  
  
    if 'is_active' in data:  
        user.is_active = data['is_active']  
  
    if 'password' in data and data['password']:  
        user.password_hash = bcrypt.generate_password_hash(data['password']).decode('utf-8')  
  
    db.session.commit()  
  
    AuditService.log(
        current_user.id,
        'update_user',
        'users',
        before_state=before_state,
        after_state=user.to_dict(),
        details=f'Updated user: {user.email}',
        user_email=current_user.email,
    )  
  
    return jsonify({  
        'message': 'User updated successfully',  
        'user': user.to_dict()  
    }), 200  
 
@user_bp.route('/<int:user_id>', methods=['DELETE'])  
@login_required  
@admin_required  
def delete_user(user_id):  
    if current_app.config.get('READ_ONLY', False):  
        return jsonify({'error': 'Read-only mode: user deletion disabled'}), 403  
  
    if user_id == current_user.id:  
        return jsonify({'error': 'Cannot delete your own account'}), 400  
  
    user = User.query.get_or_404(user_id)  
    before_state = user.to_dict()  
  
    db.session.delete(user)  
    db.session.commit()  
  
    AuditService.log(
        current_user.id,
        'delete_user',
        'users',
        before_state=before_state,
        details=f'Deleted user: {before_state.get("email", user_id)}',
        user_email=current_user.email,
    )  
  
    return jsonify({'message': 'User deleted successfully'}), 200 
