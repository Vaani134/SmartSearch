from typing import List, Dict, Any, Set
import re

class SuggestionEngine:
    def __init__(self, df: Any):
        self.df = df

    def get_did_you_mean(self, original_query: str, top_result: Dict[str, Any]) -> str:
        """
        Suggest correct query based on the best match.
        Only if the best match is significantly different from the original query.
        """
        if not top_result or top_result.get('final_score', 0) < 80:
            return ""
        
        target_name = top_result.get('name', '')
        if target_name.lower().strip() == original_query.lower().strip():
            return ""
            
        return target_name

    def get_category_suggestions(self, top_results: List[Dict[str, Any]], limit: int = 3) -> List[str]:
        """
        Suggest categories based on top results.
        """
        categories = []
        seen = set()
        for res in top_results:
            cat = res.get('category')
            if cat and cat not in seen:
                categories.append(cat)
                seen.add(cat)
                if len(categories) >= limit:
                    break
        return categories

    def extract_keyword_tags(self, top_results: List[Dict[str, Any]], limit: int = 8) -> List[str]:
        """
        Extract important keywords from top results.
        Simple frequency based approach or just unique brands/categories.
        """
        tags = set()
        for res in top_results:
            # Add brand
            brand = res.get('brand')
            if brand and brand.lower() != 'nan':
                tags.add(brand)
            
            # Add some words from name
            name = res.get('name', '')
            words = re.findall(r'\w+', name)
            for word in words:
                if len(word) > 4: # Only meaningful words
                     tags.add(word.capitalize())
                if len(tags) >= limit:
                    break
            if len(tags) >= limit:
                break
        return list(tags)
