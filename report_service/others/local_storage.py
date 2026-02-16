"""
Local Storage Utility
Handles file storage for reports. Designed for easy migration to S3.
"""
import os
from pathlib import Path
from typing import Optional


class LocalStorage:
    """Local file system storage handler for reports"""
    
    BASE_DIR = "storage/reports"
    
    def get_report_path(self, tenant_id: int, department_id: int, report_id: int) -> str:
        """
        Get the storage path for a report.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            report_id: Report ID
            
        Returns:
            Relative path string
        """
        return f"{self.BASE_DIR}/tenant-{tenant_id}/department-{department_id}/reports/{report_id}"
    
    def save_file(self, relative_path: str, file_name: str) -> str:
        """
        Save a file to local storage.
        
        Args:
            relative_path: Relative directory path
            file_name: File name
            
        Returns:
            Full absolute path to saved file
        """
        # Create directory if it doesn't exist
        full_dir = Path(relative_path)
        full_dir.mkdir(parents=True, exist_ok=True)
        
        # Full file path
        full_path = full_dir / file_name
        
        return str(full_path.absolute())
    
    def get_file_path(self, relative_path: str, file_name: str) -> str:
        """
        Get the full path to a file (without creating it).
        
        Args:
            relative_path: Relative directory path
            file_name: File name
            
        Returns:
            Full absolute path
        """
        full_path = Path(relative_path) / file_name
        return str(full_path.absolute())
    
    def file_exists(self, file_path: str) -> bool:
        """
        Check if a file exists.
        
        Args:
            file_path: Full file path
            
        Returns:
            True if file exists, False otherwise
        """
        return os.path.exists(file_path)
    
    def delete_file(self, file_path: str) -> bool:
        """
        Delete a file.
        
        Args:
            file_path: Full file path
            
        Returns:
            True if deleted, False otherwise
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
        except Exception:
            return False

