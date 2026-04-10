from extensions import db
from datetime import datetime
from sqlalchemy import Numeric


class Product(db.Model):
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.String(100), unique=True, nullable=False, index=True)
    title = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(255), index=True)
    brand = db.Column(db.String(255), index=True)
    price = db.Column(Numeric(10, 2))
    stock = db.Column(db.Integer, default=0)
    sku = db.Column(db.String(100), index=True)
    main_image = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'brand': self.brand,
            'price': float(self.price) if self.price else None,
            'stock': self.stock,
            'sku': self.sku,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
