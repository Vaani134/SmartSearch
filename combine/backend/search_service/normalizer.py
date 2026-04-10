import re

def normalize_text(text: str) -> str:
    """
    Production-grade text normalization.
    - Convert to lowercase
    - Remove price patterns
    - Remove text inside brackets/parentheses
    - Remove special characters
    - Trim and normalize whitespace
    """
    if not text or not isinstance(text, str):
        return ""
    
    # 1. Lowercase
    text = text.lower()
    
    # 2. Remove prices (e.g., $20.00, $ 20.00)
    text = re.sub(r'\$\s*\d+\.?\d*', ' ', text)
    
    # 3. Remove content in brackets/parentheses
    text = re.sub(r'[\[\(\{].*?[\]\)\}]', ' ', text)
    
    # 4. Remove special characters (keep alphanumeric and spaces)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    
    # 5. Normalize whitespace (remove extra spaces)
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text
