from flask import Blueprint, request, jsonify, current_app  
from flask_login import login_required, current_user  
from extensions import db  
from models.product import Product  
from services.audit_service import AuditService  
from services.rbac_service import admin_required  
import csv  
import io  
  
import_bp = Blueprint('import', __name__)  
 
@import_bp.route('/import-products', methods=['POST'])  
@login_required  
@admin_required  
def import_products():  
    if current_app.config.get('READ_ONLY', False):  
        return jsonify({'error': 'Read-only mode: import disabled'}), 403  
  
    if 'file' not in request.files:  
        return jsonify({'error': 'No file provided'}), 400  
  
    file = request.files['file']  
  
    if file.filename == '':  
        return jsonify({'error': 'No file selected'}), 400  
  
    if not file.filename.endswith('.csv'):  
        return jsonify({'error': 'Only CSV files are allowed'}), 400  
  
    try:  
        stream = io.StringIO(file.stream.read().decode('UTF8'), newline=None)  
        csv_reader = csv.DictReader(stream)  
  
        required_columns = ['product_id', 'title']  
        if not all(col in csv_reader.fieldnames for col in required_columns):  
            return jsonify({'error': 'CSV must contain columns: ' + ', '.join(required_columns)}), 400  
  
        created_count = 0  
        updated_count = 0  
        error_count = 0  
        errors = []  
 
        for row_num, row in enumerate(csv_reader, start=2):  
            try:  
                product_id = row.get('product_id', '').strip()  
                title = row.get('title', '').strip()  
  
                if not product_id or not title:  
                    errors.append(f'Row {row_num}: Missing product_id or title')  
                    error_count += 1  
                    continue  
  
                product = Product.query.filter_by(product_id=product_id).first()  
  
                if product:  
                    product.title = title  
                    product.description = row.get('description', '').strip()  
                    product.category = row.get('category', '').strip()  
                    product.brand = row.get('brand', '').strip()  
                    product.sku = row.get('sku', '').strip()  
 
                    try:  
                        product.price = float(row.get('price', 0)) if row.get('price') else None  
                    except ValueError:  
                        product.price = None  
  
                    try:  
                        product.stock = int(row.get('stock', 0)) if row.get('stock') else 0  
                    except ValueError:  
                        product.stock = 0  
  
                    updated_count += 1  
                else:  
                    product = Product(  
                        product_id=product_id,  
                        title=title,  
                        description=row.get('description', '').strip(),  
                        category=row.get('category', '').strip(),  
                        brand=row.get('brand', '').strip(),  
                        sku=row.get('sku', '').strip()  
                    )  
 
                    try:  
                        product.price = float(row.get('price', 0)) if row.get('price') else None  
                    except ValueError:  
                        product.price = None  
  
                    try:  
                        product.stock = int(row.get('stock', 0)) if row.get('stock') else 0  
                    except ValueError:  
                        product.stock = 0  
  
                    db.session.add(product)  
                    created_count += 1  
  
            except Exception as e:  
                errors.append(f'Row {row_num}: {str(e)}')  
                error_count += 1  
  
        db.session.commit()  
 
        AuditService.log(
            current_user.id,
            'import_products',
            'products',
            after_state={'created': created_count, 'updated': updated_count, 'errors': error_count},
            details=f'CSV import: {created_count} created, {updated_count} updated, {error_count} errors',
            user_email=current_user.email,
        )  
  
        return jsonify({  
            'message': 'Import completed',  
            'created': created_count,  
            'updated': updated_count,  
            'errors': error_count,  
            'error_details': errors[:10]  
        }), 200  
  
    except Exception as e:  
        db.session.rollback()  
        return jsonify({'error': f'Import failed: {str(e)}'}), 500 
