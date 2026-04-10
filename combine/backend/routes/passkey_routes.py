from flask import Blueprint, request, jsonify, session
from flask_login import login_required, current_user, login_user
from extensions import db
from models.user import User
from models.passkey import Passkey
from services.audit_service import AuditService
from fido2.server import Fido2Server
from fido2.webauthn import (
    PublicKeyCredentialRpEntity,
    PublicKeyCredentialDescriptor,
    PublicKeyCredentialType,
    UserVerificationRequirement,
    AttestedCredentialData,
)
from fido2 import cbor
from datetime import datetime
import os
import logging
import base64


passkey_bp = Blueprint('passkeys', __name__)
logger = logging.getLogger(__name__)

rp = PublicKeyCredentialRpEntity(
    id=os.environ.get('RP_ID', 'localhost'),
    name=os.environ.get('RP_NAME', 'Product Search System')
)

_origin = os.environ.get('ORIGIN', 'http://localhost:5173')
_allowed_origins = {
    _origin,
    # Also allow 127.0.0.1 variant so both addresses work during dev
    _origin.replace('localhost', '127.0.0.1'),
    _origin.replace('127.0.0.1', 'localhost'),
}

server = Fido2Server(
    rp,
    verify_origin=lambda o: o in _allowed_origins,
)

def b64url_encode(data: bytes) -> str:
    """Convert bytes to Base64URL string (without padding)"""
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')

def b64url_decode(data: str) -> bytes:
    """Convert Base64URL string to bytes"""
    # Add padding if needed
    padding = 4 - (len(data) % 4)
    if padding != 4:
        data += '=' * padding
    return base64.urlsafe_b64decode(data)

def serialize_webauthn_data(data):
    """Recursively convert bytes to Base64URL strings in WebAuthn data"""
    if isinstance(data, bytes):
        return b64url_encode(data)
    elif isinstance(data, dict):
        return {key: serialize_webauthn_data(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [serialize_webauthn_data(item) for item in data]
    elif isinstance(data, tuple):
        return [serialize_webauthn_data(item) for item in data]
    else:
        return data

@passkey_bp.route('/register/begin', methods=['POST'])
@login_required
def register_begin():
    try:
        user = current_user
        
        # Get existing credentials to exclude
        exclude_credentials = [
            PublicKeyCredentialDescriptor(
                type=PublicKeyCredentialType.PUBLIC_KEY,
                id=pk.credential_id
            )
            for pk in user.passkeys.all()
        ]
        
        logger.info(f"Starting passkey registration for user {user.id}")
        
        # Create registration data
        # user.id must be bytes — use big-endian 4-byte int so the browser
        # receives raw bytes (not a base64url string that gets double-encoded)
        registration_data, state = server.register_begin(
            {
                "id": user.id.to_bytes(4, 'big'),
                "name": user.email,
                "displayName": user.full_name,
            },
            exclude_credentials,
            user_verification=UserVerificationRequirement.PREFERRED,
        )

        # Encode state with CBOR — avoids JSON serialization issues with bytes
        session['passkey_state'] = b64url_encode(cbor.encode(state))
        
        logger.debug(f"Registration data type: {type(registration_data)}")
        logger.debug(f"Registration data class: {registration_data.__class__.__name__}")
        
        # The fido2 library returns a CredentialCreationOptions object
        # Access the public_key attribute which contains the actual options
        if hasattr(registration_data, 'public_key'):
            public_key_options = registration_data.public_key
            logger.debug(f"Public key options type: {type(public_key_options)}")
        else:
            # Fallback: treat as dict-like object
            public_key_options = registration_data
        
        # Convert to dict and serialize bytes to Base64URL
        options_dict = dict(public_key_options)
        response_data = serialize_webauthn_data(options_dict)

        if not response_data.get('challenge'):
            logger.error(f"Challenge missing. Keys: {list(response_data.keys())}")
            return jsonify({'error': 'Invalid registration data: challenge missing'}), 500

        logger.info(f"Passkey registration challenge created for user {user.id}")
        return jsonify(response_data), 200
        
    except Exception as e:
        logger.error(f"Passkey registration begin failed: {str(e)}", exc_info=True)
        return jsonify({'error': f'Registration failed: {str(e)}'}), 500

@passkey_bp.route('/register/complete', methods=['POST'])
@login_required
def register_complete():
    try:
        data = request.get_json()
        
        if 'passkey_state' not in session:
            logger.error("No passkey_state in session")
            return jsonify({'error': 'No registration in progress. Please try again.'}), 400

        if not data or 'credential' not in data:
            logger.error("No credential data received")
            return jsonify({'error': 'Invalid request data'}), 400

        logger.info(f"Completing passkey registration for user {current_user.id}")

        # Decode CBOR state from session
        state = cbor.decode(b64url_decode(session.pop('passkey_state')))

        credential = data['credential']
        logger.debug(f"Credential keys: {list(credential.keys())}")
        logger.debug(f"Response keys: {list(credential.get('response', {}).keys())}")

        auth_data = server.register_complete(state, response=credential)

        # register_complete returns AuthenticatorData
        # sign counter is auth_data.counter, credential is auth_data.credential_data
        passkey = Passkey(
            user_id=current_user.id,
            credential_id=auth_data.credential_data.credential_id,
            public_key=cbor.encode(auth_data.credential_data),
            sign_count=auth_data.counter,
            device_name=data.get('device_name', 'Unnamed Device')
        )
        
        db.session.add(passkey)
        db.session.commit()
        
        logger.info(f"Passkey registered successfully for user {current_user.id}")
        
        AuditService.log(
            current_user.id,
            'passkey_register',
            'passkeys',
            after_state={'device_name': passkey.device_name},
            details=f'Registered passkey: {passkey.device_name}',
            user_email=current_user.email,
        )
        
        return jsonify({
            'message': 'Passkey registered successfully',
            'passkey': passkey.to_dict()
        }), 201
        
    except Exception as e:
        logger.error(f"Passkey registration complete failed: {str(e)}", exc_info=True)
        # Clean up session state on error
        session.pop('passkey_state', None)
        return jsonify({'error': f'Registration failed: {str(e)}'}), 400

@passkey_bp.route('/login/begin', methods=['POST'])
def login_begin():
    try:
        data = request.get_json()
        
        if not data or not data.get('email'):
            return jsonify({'error': 'Email required'}), 400
        
        user = User.query.filter_by(email=data['email']).first()
        
        if not user:
            logger.warning(f"Passkey login attempt for non-existent user: {data['email']}")
            return jsonify({'error': 'User not found'}), 404
        
        user_passkeys = user.passkeys.all()
        
        if not user_passkeys:
            logger.warning(f"No passkeys registered for user: {user.email}")
            return jsonify({'error': 'No passkeys registered for this account'}), 404
        
        credentials = [
            PublicKeyCredentialDescriptor(
                type=PublicKeyCredentialType.PUBLIC_KEY,
                id=pk.credential_id
            )
            for pk in user_passkeys
        ]
        
        logger.info(f"Starting passkey login for user {user.id}")
        
        auth_data, state = server.authenticate_begin(
            credentials,
            user_verification=UserVerificationRequirement.PREFERRED
        )
        
        session['passkey_auth_state'] = b64url_encode(cbor.encode(state))
        session['passkey_user_id'] = user.id
        
        # Serialize the authentication data (same pattern as register_begin)
        auth_options = auth_data.public_key if hasattr(auth_data, 'public_key') else auth_data
        auth_dict = dict(auth_options)
        serialized_data = serialize_webauthn_data(auth_dict)
        
        logger.info(f"Passkey login challenge created for user {user.id}")
        
        return jsonify(serialized_data), 200
        
    except Exception as e:
        logger.error(f"Passkey login begin failed: {str(e)}", exc_info=True)
        return jsonify({'error': f'Login failed: {str(e)}'}), 500

@passkey_bp.route('/login/complete', methods=['POST'])
def login_complete():
    try:
        data = request.get_json()
        
        if 'passkey_auth_state' not in session or 'passkey_user_id' not in session:
            logger.error("No passkey_auth_state in session")
            return jsonify({'error': 'No authentication in progress. Please try again.'}), 400
        
        if not data or 'credential' not in data:
            logger.error("No credential data received")
            return jsonify({'error': 'Invalid request data'}), 400
        
        user_id = session.get('passkey_user_id')
        user = User.query.get(user_id)
        
        if not user:
            logger.error(f"User {user_id} not found during passkey login")
            session.pop('passkey_auth_state', None)
            session.pop('passkey_user_id', None)
            return jsonify({'error': 'User not found'}), 404
        
        logger.info(f"Completing passkey login for user {user.id}")

        # Get credential from request
        credential = data['credential']
        logger.debug(f"Auth credential keys: {list(credential.keys())}")

        # Decode credential ID to find the stored passkey
        credential_id_b64 = credential.get('id') or credential.get('rawId')
        if not credential_id_b64:
            logger.error("No credential ID in response")
            return jsonify({'error': 'Invalid credential data'}), 400

        try:
            credential_id = b64url_decode(credential_id_b64)
        except Exception as e:
            logger.error(f"Failed to decode credential ID: {str(e)}")
            return jsonify({'error': 'Invalid credential ID format'}), 400

        passkey = Passkey.query.filter_by(
            user_id=user.id,
            credential_id=credential_id
        ).first()

        if not passkey:
            logger.error(f"Passkey not found for user {user.id}")
            return jsonify({'error': 'Passkey not found'}), 404

        stored_cred = AttestedCredentialData(cbor.decode(passkey.public_key))

        # Decode CBOR state and verify
        auth_state = cbor.decode(b64url_decode(session.pop('passkey_auth_state')))
        server.authenticate_complete(auth_state, [stored_cred], response=credential)
        
        # Update passkey usage
        passkey.sign_count += 1
        passkey.last_used = datetime.utcnow()
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        # Log in the user
        login_user(user)
        
        # Clean up session
        session.pop('passkey_user_id', None)
        
        logger.info(f"Passkey login successful for user {user.id}")
        
        AuditService.log(
            user.id,
            'passkey_login',
            'auth',
            after_state={'device_name': passkey.device_name},
            details=f'Passkey login via: {passkey.device_name}',
            user_email=user.email,
        )
        
        return jsonify({
            'message': 'Login successful',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Passkey login complete failed: {str(e)}", exc_info=True)
        # Clean up session on error
        session.pop('passkey_auth_state', None)
        session.pop('passkey_user_id', None)
        return jsonify({'error': f'Authentication failed: {str(e)}'}), 400

@passkey_bp.route('', methods=['GET'])
@login_required
def get_passkeys():
    try:
        passkeys = current_user.passkeys.all()
        return jsonify({'passkeys': [pk.to_dict() for pk in passkeys]}), 200
    except Exception as e:
        logger.error(f"Get passkeys failed: {str(e)}", exc_info=True)
        return jsonify({'error': 'Failed to retrieve passkeys'}), 500

@passkey_bp.route('/<int:passkey_id>', methods=['DELETE'])
@login_required
def delete_passkey(passkey_id):
    try:
        passkey = Passkey.query.get_or_404(passkey_id)
        
        if passkey.user_id != current_user.id:
            
            logger.warning(f"User {current_user.id} attempted to delete passkey {passkey_id} belonging to user {passkey.user_id}")
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        device_name = passkey.device_name
        
        db.session.delete(passkey)
        db.session.commit()
        
        logger.info(f"Passkey {passkey_id} deleted by user {current_user.id}")
        
        AuditService.log(
            current_user.id,
            'passkey_delete',
            'passkeys',
            before_state={'device_name': device_name},
            details=f'Deleted passkey: {device_name}',
            user_email=current_user.email,
        )
        
        return jsonify({'message': 'Passkey deleted successfully'}), 200
        
    except Exception as e:
        logger.error(f"Delete passkey failed: {str(e)}", exc_info=True)
        return jsonify({'error': 'Failed to delete passkey'}), 500
