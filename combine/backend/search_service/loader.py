import logging  
import pandas as pd  
import re  
from sqlalchemy import text  
from flask import current_app  
from extensions import db  
from .normalizer import normalize_text  
  
logger = logging.getLogger(__name__)  
  
def _safe_table_name(name: str) -> str:  
    if not re.match(r'^[A-Za-z0-9_]+$', name):  
        raise ValueError(f'Invalid table name: {name}')  
    return name  
  
def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:  
    if 'name' not in df.columns:  
        if 'title' in df.columns:  
            df['name'] = df['title']  
        elif 'product_name' in df.columns:  
            df['name'] = df['product_name']  
        else:  
            df['name'] = ''  
    if 'sub_cateory' not in df.columns:  
        if 'sub_category' in df.columns:  
            df['sub_cateory'] = df['sub_category']  
        elif 'subcategory' in df.columns:  
            df['sub_cateory'] = df['subcategory']  
        else:  
            df['sub_cateory'] = ''  
    if 'barcode' not in df.columns:  
        if 'sku' in df.columns:  
            df['barcode'] = df['sku']  
        else:  
            df['barcode'] = ''  
    if 'item_code' not in df.columns:  
        if 'sku' in df.columns:  
            df['item_code'] = df['sku']  
        else:  
            df['item_code'] = ''  
    if 'product_id' not in df.columns:  
        if 'id' in df.columns:  
            df['product_id'] = df['id'].astype(str)  
        else:  
            df['product_id'] = df.index.astype(str)  
    return df  
  
def load_product_data(table_name: str):  
    table = _safe_table_name(table_name)  
  
    try:  
        engine = db.get_engine(current_app, bind='products_ro')  
        df = pd.read_sql(text(f'SELECT * FROM {table}'), engine)  
    except Exception:  
        logger.error('Failed to load products from read-only database', exc_info=True)  
        raise  
  
    if df.empty:  
        logger.warning('No products found in database table %s.', table)  
  
    df = df.fillna('')  
    df = _normalize_columns(df)  
  
    def create_searchable(row):  
        parts = [  
            str(row.get('name', '')),  
            str(row.get('brand', '')),  
            str(row.get('category', '')),  
            str(row.get('sub_cateory', '')),  
            str(row.get('barcode', ''))  
        ]  
        return ' '.join([p for p in parts if p and p.lower() != 'nan' and p.lower() != 'null'])  
  
    df['raw_searchable'] = df.apply(create_searchable, axis=1)  
    df['normalized_searchable'] = df['raw_searchable'].apply(normalize_text)  
  
    return df 
