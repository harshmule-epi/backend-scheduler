"""
Help Service Business Logic
"""

from typing import Dict, List, Any, Optional
from .help_content import (
    get_module_help,
    get_all_modules,
    get_subsection_help,
    HELP_CONTENT
)


class HelpService:
    """Service for providing help content"""
    
    def __init__(self):
        pass
    
    def get_module_help(self, module_name: str) -> Dict[str, Any]:
        """
        Get help content for a specific module.
        
        Args:
            module_name: Name of the module
            
        Returns:
            Dictionary containing help content
        """
        return get_module_help(module_name)
    
    def get_all_modules(self) -> List[str]:
        """
        Get list of all available modules.
        
        Returns:
            List of module names
        """
        return get_all_modules()
    
    def get_all_modules_with_details(self) -> List[Dict[str, Any]]:
        """
        Get list of all available modules with complete detailed data.
        This returns the same structure as get_module_help() for each module,
        allowing frontend to get all module information in one API call.
        
        Returns:
            List of dictionaries containing complete module help data (same as individual module endpoint)
        """
        modules_list = []
        
        for module_name in get_all_modules():
            # Get full module help data (same as individual module endpoint)
            module_help = get_module_help(module_name)
            
            # Return complete module data including subsections
            modules_list.append(module_help)
        
        return modules_list
    
    def get_subsection_help(
        self, 
        module_name: str, 
        subsection: str
    ) -> Dict[str, Any]:
        """
        Get help content for a specific subsection.
        
        Args:
            module_name: Name of the module
            subsection: Name of the subsection
            
        Returns:
            Dictionary containing subsection help content
        """
        return get_subsection_help(module_name, subsection)
    
    def search_help(
        self, 
        query: str, 
        module: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search help content across all modules or within a specific module.
        
        Args:
            query: Search query (case-insensitive)
            module: Optional module name to limit search
            
        Returns:
            List of matching help content items
        """
        query_lower = query.lower()
        results = []
        
        # Determine which modules to search
        modules_to_search = [module] if module else get_all_modules()
        
        for mod_name in modules_to_search:
            if mod_name not in HELP_CONTENT:
                continue
                
            mod_content = HELP_CONTENT[mod_name]
            
            # Search in overview
            if query_lower in mod_content.get("overview", "").lower():
                results.append({
                    "module": mod_name,
                    "type": "overview",
                    "content": mod_content.get("overview"),
                    "match": "overview"
                })
            
            # Search in key concepts
            for concept in mod_content.get("key_concepts", []):
                if query_lower in concept.lower():
                    results.append({
                        "module": mod_name,
                        "type": "concept",
                        "content": concept,
                        "match": "key_concept"
                    })
            
            # Search in features
            for feature in mod_content.get("features", []):
                if query_lower in feature.lower():
                    results.append({
                        "module": mod_name,
                        "type": "feature",
                        "content": feature,
                        "match": "feature"
                    })
            
            # Search in subsections
            for sub_name, sub_content in mod_content.get("subsections", {}).items():
                if query_lower in sub_content.get("title", "").lower():
                    results.append({
                        "module": mod_name,
                        "subsection": sub_name,
                        "type": "subsection",
                        "title": sub_content.get("title"),
                        "content": sub_content.get("content"),
                        "match": "subsection_title"
                    })
                elif query_lower in sub_content.get("content", "").lower():
                    results.append({
                        "module": mod_name,
                        "subsection": sub_name,
                        "type": "subsection",
                        "title": sub_content.get("title"),
                        "content": sub_content.get("content"),
                        "match": "subsection_content"
                    })
                
                # Search in subsection items
                for item in sub_content.get("items", []):
                    if isinstance(item, dict):
                        for key, value in item.items():
                            if isinstance(value, str) and query_lower in value.lower():
                                results.append({
                                    "module": mod_name,
                                    "subsection": sub_name,
                                    "type": "item",
                                    "item": item,
                                    "match": f"item_{key}"
                                })
                                break
        
        return results

