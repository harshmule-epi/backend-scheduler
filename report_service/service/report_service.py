"""
Report Service
Business logic for report generation and management.
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, text

from models.report import Report
from models.resident import Resident
from models.block import Block
from models.rotation import Rotation
from models.assignment import Assignment
from models.department import Department
from models.violation import Violation
from models.preference import Preference
from models.rule import Rule
from models.schedule_run import ScheduleRun

from ..others.local_storage import LocalStorage
from ..others.excel_utils import ExcelGenerator
from ..others.pdf_utils import PDFGenerator
from ..others.common_utils import ReportCommonUtils, set_tenant_schema_context_sync


class ReportService:
    """Service for report operations"""
    
    def __init__(self, db: Session):
        self.db = db
        self.storage = LocalStorage()
        self.excel_gen = ExcelGenerator()
        self.pdf_gen = PDFGenerator()
        self.utils = ReportCommonUtils(db)
    
    def _set_schema_context(self, tenant_id: int):
        """Set PostgreSQL search_path to tenant schema"""
        set_tenant_schema_context_sync(self.db, tenant_id)
    
    def _load_cohort_sequences(
        self, 
        tenant_id: int, 
        department_id: int, 
        academic_year: str
    ) -> Dict[str, Dict[int, str]]:
        """
        Load cohort rotation sequences from database.
        
        Returns:
            Dict mapping cohort -> block_number -> rotation_type
            e.g., {"A": {1: "ROTATION", 2: "ROTATION", 3: "NIGHT/ELEC", 4: "CLINIC", ...}}
        """
        try:
            from models.cohort_rotation_sequence import CohortRotationSequence
            
            sequences = self.db.query(CohortRotationSequence).filter(
                CohortRotationSequence.tenant_id == tenant_id,
                CohortRotationSequence.department_id == department_id,
                CohortRotationSequence.academic_year == academic_year
            ).all()
            
            result = {}
            for seq in sequences:
                cohort = seq.cohort
                if cohort not in result:
                    result[cohort] = {}
                result[cohort][seq.block_number] = seq.rotation_type
            
            return result
        except Exception as e:
            # Return default pattern if table doesn't exist or query fails
            return self._get_default_cohort_sequences()
    
    def _get_default_cohort_sequences(self) -> Dict[str, Dict[int, str]]:
        """
        Get default cohort sequences pattern.
        Pattern (repeating every 4 blocks):
        - Cohort A: ROTATION, ROTATION, NIGHT/ELEC, CLINIC
        - Cohort B: ROTATION, ROTATION, CLINIC, NIGHT/ELEC
        - Cohort C: NIGHT/ELEC, CLINIC, ROTATION, ROTATION
        - Cohort D: CLINIC, NIGHT/ELEC, ROTATION, ROTATION
        """
        patterns = {
            'A': ['ROTATION', 'ROTATION', 'NIGHT/ELEC', 'CLINIC'],
            'B': ['ROTATION', 'ROTATION', 'CLINIC', 'NIGHT/ELEC'],
            'C': ['NIGHT/ELEC', 'CLINIC', 'ROTATION', 'ROTATION'],
            'D': ['CLINIC', 'NIGHT/ELEC', 'ROTATION', 'ROTATION'],
        }
        
        result = {}
        for cohort, pattern in patterns.items():
            result[cohort] = {}
            for block_num in range(1, 27):
                cycle_position = (block_num - 1) % 4
                result[cohort][block_num] = pattern[cycle_position]
        
        return result
    
    # =====================================================
    # Master Grid Report
    # =====================================================
    
    def get_master_grid_data(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str,
        include_fairness: bool = False,
        include_violations: bool = False,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
        rotation_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get Master Grid data in JSON format (for view mode).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            include_fairness: Include fairness metrics
            include_violations: Include violations
            page: Page number (default: 1, only applies to view mode)
            page_size: Items per page (default: 50, only applies to view mode)
            
        Returns:
            Dictionary with master grid data in JSON format, including pagination metadata if pagination is applied
        """
        self._set_schema_context(tenant_id)
        
        # Load data
        residents = self.utils.get_residents(tenant_id, department_id, academic_year)
        blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
        rotations = self.utils.get_rotations(tenant_id, department_id)
        assignments = self.utils.get_assignments(tenant_id, department_id, academic_year)
        
        # Create rotation lookup
        rotation_map = {r["id"]: r["code"] for r in rotations}

        # Optional rotation-wise filter: keep only assignments for a specific rotation_code
        if rotation_code:
            rotation_code_upper = rotation_code.upper()
            valid_rotation_ids = {
                r_id for r_id, code in rotation_map.items() if code == rotation_code_upper
            }
            assignments = [
                a for a in assignments if a.get("rotation_id") in valid_rotation_ids
            ]
        
        # Create block lookup
        block_map = {b["id"]: b for b in blocks}
        
        # Create assignment map: (resident_id, block_id) -> rotation_code
        assignment_map = {}
        for assignment in assignments:
            key = (assignment["resident_id"], assignment["block_id"])
            rot_code = rotation_map.get(assignment.get("rotation_id"), "")
            assignment_map[key] = rot_code
        
        # Ordered rotation codes for count columns (match Excel: display_order then code)
        sorted_rotations = sorted(
            rotations,
            key=lambda r: (r.get("display_order") is None, r.get("display_order") or 0, (r.get("code") or "").upper()),
        )
        ordered_rotation_codes = [(r.get("code") or "").upper() for r in sorted_rotations if (r.get("code") or "").strip()]
        
        # Sort residents by cohort (A, B, C, D) then by name
        def cohort_sort_key(resident):
            cohort = resident.get("cohort", "").upper()
            # Define cohort order: A, B, C, D, then others
            cohort_order = {"A": 1, "B": 2, "C": 3, "D": 4}
            cohort_priority = cohort_order.get(cohort, 99)  # Unknown cohorts go last
            name = f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip()
            return (cohort_priority, name)
        
        sorted_residents = sorted(residents, key=cohort_sort_key)
        
        # Build resident grid items
        resident_items = []
        for resident in sorted_residents:
            resident_id = resident["id"]
            resident_name = f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip()
            pgy = str(resident.get("pgy_level", ""))
            track = resident.get("track")
            cohort = resident.get("cohort", "")
            
            # Build assignments dictionary
            assignments_dict = {}
            rotation_counts: Dict[str, int] = {}
            for block in sorted(blocks, key=lambda x: x.get("block_number", 0)):
                block_id = block["id"]
                block_num = block.get("block_number", 0)
                rotation_code = assignment_map.get((resident_id, block_id), "")
                assignments_dict[f"block_{block_num}"] = rotation_code
                if rotation_code:
                    key = (rotation_code or "").upper().strip()
                    if key:
                        rotation_counts[key] = rotation_counts.get(key, 0) + 1
            
            # Rotation counts per rotation code (one count per rotation, 0 if none)
            rotation_counts_full = {code: rotation_counts.get(code, 0) for code in ordered_rotation_codes}
            
            # Calculate fairness score if requested
            fairness_score = None
            if include_fairness:
                resident_assignments = [a for a in assignments if a["resident_id"] == resident_id]
                fairness_scores = [a.get("fairness_score") for a in resident_assignments if a.get("fairness_score") is not None]
                if fairness_scores:
                    fairness_score = round(sum(fairness_scores) / len(fairness_scores), 2)
            
            # Calculate violations count if requested
            violations_count = None
            if include_violations:
                violations = self.db.query(Violation).filter(
                    Violation.resident_id == resident_id,
                    Violation.tenant_id == tenant_id,
                    Violation.department_id == department_id,
                    Violation.resolved == False
                ).count()
                violations_count = violations
            
            resident_items.append({
                "resident_id": resident_id,
                "name": resident_name,
                "pgy": pgy,
                "track": track,
                "cohort": cohort,
                "assignments": assignments_dict,
                "rotation_counts": rotation_counts_full,
                "fairness_score": fairness_score,
                "violations": violations_count
            })
        
        # Apply pagination if page and page_size are provided
        total_records = len(resident_items)
        
        # Default values for pagination
        if page is None:
            page = 1
        if page_size is None:
            page_size = 50
        
        # Apply pagination
        offset = (page - 1) * page_size
        total_pages = (total_records + page_size - 1) // page_size if total_records > 0 else 0
        paginated_residents = resident_items[offset:offset + page_size]
        
        # Build response in specified format
        result = {
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
            "data": {
                "academic_year": academic_year,
                "department_id": department_id,
                "residents": paginated_residents,
                "blocks": blocks,
                "rotation_codes": ordered_rotation_codes,
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z"
            }
        }
        
        return result
    
    def generate_master_grid(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        academic_year: str,
        include_fairness: bool = False,
        include_violations: bool = False,
        generated_by_name: Optional[str] = None,
        rotation_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate Master Grid Excel report.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            user_id: User ID who generated the report
            academic_year: Academic year
            include_fairness: Include fairness metrics
            include_violations: Include violations
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Verify department exists before creating report (to avoid FK constraint violation)
        department = self.db.query(Department).filter(
            and_(
                Department.id == department_id,
                Department.tenant_id == tenant_id
            )
        ).first()
        
        if not department:
            raise ValueError(
                f"Department with ID {department_id} not found in tenant {tenant_id}. "
                f"Please ensure the department exists in the tenant schema."
            )
        
        department_name = department.name
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="master_grid",
            report_name=f"Master Grid - {academic_year}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            
            # Load data
            residents = self.utils.get_residents(tenant_id, department_id, academic_year)
            blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
            rotations = self.utils.get_rotations(tenant_id, department_id)
            assignments = self.utils.get_assignments(tenant_id, department_id, academic_year)
            
            # Create rotation lookup
            rotation_map = {r["id"]: r["code"] for r in rotations}

            # Optional rotation-wise filter: keep only assignments for a specific rotation_code
            if rotation_code:
                rotation_code_upper = rotation_code.upper()
                valid_rotation_ids = {
                    r_id for r_id, code in rotation_map.items() if code == rotation_code_upper
                }
                assignments = [
                    a for a in assignments if a.get("rotation_id") in valid_rotation_ids
                ]
            
            # Create assignment map: (resident_id, block_id) -> rotation_code
            assignment_map = {}
            for assignment in assignments:
                key = (assignment["resident_id"], assignment["block_id"])
                rot_code = rotation_map.get(assignment.get("rotation_id"), "")
                assignment_map[key] = rot_code
            
            # Enrich residents with fairness and violations if requested
            if include_fairness:
                for resident in residents:
                    resident_id = resident["id"]
                    resident_assignments = [a for a in assignments if a["resident_id"] == resident_id]
                    fairness_scores = [a.get("fairness_score") for a in resident_assignments if a.get("fairness_score") is not None]
                    if fairness_scores:
                        resident["fairness_score"] = round(sum(fairness_scores) / len(fairness_scores), 2)
            
            if include_violations:
                for resident in residents:
                    resident_id = resident["id"]
                    violations = self.db.query(Violation).filter(
                        Violation.resident_id == resident_id,
                        Violation.tenant_id == tenant_id,
                        Violation.department_id == department_id,
                        Violation.resolved == False
                    ).count()
                    resident["violations_count"] = violations
            
            # Load cohort sequences for block type coloring
            cohort_sequences = self._load_cohort_sequences(tenant_id, department_id, academic_year)
            
            # Generate Excel file
            file_path = self.storage.get_report_path(tenant_id, department_id, report.id)
            file_name = f"master_grid_{academic_year.replace('-', '_')}_{report.id}.xlsx"
            full_path = self.storage.save_file(file_path, file_name)
            
            self.excel_gen.generate_master_grid(
                file_path=full_path,
                residents=residents,
                blocks=blocks,
                assignments=assignment_map,
                academic_year=academic_year,
                department_name=department_name,
                generated_by_name=generated_by_name or "System",
                include_fairness=include_fairness,
                include_violations=include_violations,
                db=self.db,
                tenant_id=tenant_id,
                department_id=department_id,
                cohort_sequences=cohort_sequences,
                rotations=rotations,
            )
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "xlsx"
            report.report_format = "EXCEL"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "master_grid",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": "Master Grid report generated successfully"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                # Ignore rollback errors (transaction might not be aborted)
                pass
            
            # Refresh the report object from database after rollback
            # (rollback removes uncommitted changes, so we need to reload)
            try:
                # Use stored report_id to reload after rollback
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]  # Truncate to fit column size
                    self.db.commit()
            except Exception as update_error:
                # If update fails, try to rollback again and log the error
                try:
                    self.db.rollback()
                except:
                    pass
                # Log but don't mask the original error
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise
    
    # =====================================================
    # Compliance Report
    # =====================================================
    
    def _get_rule_category_mapping(self) -> Dict[str, str]:
        """Map rule codes to categories"""
        return {
            'R001': 'Consecutive Block',
            'R002': 'ICU Requirement',
            'R003': 'Duty Hours',
            'R004': 'Vacation',
            'R005': 'Required Rotation',
            'R006': 'Required Rotation',
            'R007': 'Required Rotation',
            'R008': 'Required Rotation',
            'R009': 'Duty Hours',
            'R010': 'Required Rotation',
            'E001': 'Elective',
            'E002': 'Elective',
            'E003': 'Elective'
        }
    
    def _map_severity_to_level(self, severity: Optional[str]) -> str:
        """Map database severity to UI severity levels"""
        if severity == "Critical":
            return "Critical"
        elif severity == "Major":
            return "High"
        elif severity == "Minor":
            return "Medium"
        return "Low"
    
    def get_compliance_violations(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str
    ) -> List[Dict[str, Any]]:
        """
        Get compliance violations with all 10 exact columns for view/download.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            
        Returns:
            List of violation dictionaries with all 10 columns
        """
        self._set_schema_context(tenant_id)
        
        # Get block IDs for the academic year
        block_ids = [b.id for b in self.db.query(Block.id).filter(
            Block.tenant_id == tenant_id,
            Block.department_id == department_id,
            Block.academic_year == academic_year
        ).all()]
        
        if not block_ids:
            return []
        
        # Fetch violations
        violations = self.db.query(Violation).filter(
            Violation.tenant_id == tenant_id,
            Violation.department_id == department_id,
            Violation.block_id.in_(block_ids),
            Violation.resolved == False
        ).order_by(Violation.created_at.asc()).all()
        
        # Fetch related data
        residents = {r.id: r for r in self.db.query(Resident).filter(
            Resident.tenant_id == tenant_id,
            Resident.department_id == department_id
        ).all()}
        
        blocks = {b.id: b for b in self.db.query(Block).filter(
            Block.id.in_(block_ids)
        ).all()}
        
        rotations = {r.id: r for r in self.db.query(Rotation).filter(
            Rotation.tenant_id == tenant_id,
            Rotation.department_id == department_id
        ).all()}
        
        rules = {r.id: r for r in self.db.query(Rule).filter(
            Rule.tenant_id == tenant_id,
            Rule.department_id == department_id
        ).all()}
        
        assignments = {a.id: a for a in self.db.query(Assignment).filter(
            Assignment.tenant_id == tenant_id,
            Assignment.department_id == department_id,
            Assignment.block_id.in_(block_ids)
        ).all()}
        
        rule_category_map = self._get_rule_category_mapping()
        
        # Group violations by key for counting
        violation_groups = {}
        violation_rows = []
        
        for violation in violations:
            resident = residents.get(violation.resident_id)
            if not resident:
                continue
            
            block = blocks.get(violation.block_id)
            rule = rules.get(violation.rule_id)
            
            # Get rotation name
            rotation_name = "N/A"
            if violation.assignment_id:
                assignment = assignments.get(violation.assignment_id)
                if assignment and assignment.rotation_id:
                    rotation = rotations.get(assignment.rotation_id)
                    if rotation:
                        rotation_name = rotation.name
            
            # Create violation key for grouping
            violation_key = (
                violation.resident_id,
                violation.block_id,
                violation.rule_id,
                violation.message
            )
            
            if violation_key not in violation_groups:
                violation_groups[violation_key] = {
                    'count': 0,
                    'first_detection': violation.created_at,
                    'violation': violation
                }
            violation_groups[violation_key]['count'] += 1
            if violation.created_at < violation_groups[violation_key]['first_detection']:
                violation_groups[violation_key]['first_detection'] = violation.created_at
        
        # Create violation rows
        for violation_key, group_data in violation_groups.items():
            violation = group_data['violation']
            resident = residents.get(violation.resident_id)
            block = blocks.get(violation.block_id)
            rule = rules.get(violation.rule_id)
            
            resident_name = f"{resident.first_name} {resident.last_name}".strip() if resident else "N/A"
            pgy_val = resident.pgy_level if resident else None
            pgy_level = f"PGY-{pgy_val}" if pgy_val not in (None, "") else "N/A"
            block_number = block.block_number if block else 0
            
            # Get rotation name
            rotation_name = "N/A"
            if violation.assignment_id:
                assignment = assignments.get(violation.assignment_id)
                if assignment and assignment.rotation_id:
                    rotation = rotations.get(assignment.rotation_id)
                    if rotation:
                        rotation_name = rotation.name
            
            rule_code = rule.rule_code if rule else "UNKNOWN"
            rule_name = rule.description if rule else violation.message
            rule_category = rule_category_map.get(rule_code, "Other")
            severity = self._map_severity_to_level(violation.severity)
            
            violation_rows.append({
                'resident_name': resident_name,
                'pgy_level': pgy_level,
                'block_number': block_number,
                'rotation': rotation_name,
                'rule_violated': rule_name,
                'rule_category': rule_category,
                'violation_description': violation.message,
                'severity': severity,
                'violation_count': group_data['count'],
                'timestamp_of_detection': group_data['first_detection'].isoformat(timespec="seconds") + "Z"
            })
        
        # Sort by resident name, then block number
        violation_rows.sort(key=lambda x: (x['resident_name'], x['block_number']))
        
        return violation_rows
    
    def get_compliance_data(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get Compliance data in JSON format (for view mode).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            page: Page number (default: 1, only applies to view mode)
            page_size: Items per page (default: 50, only applies to view mode)
            
        Returns:
            Dictionary with compliance violations in exact column format, including pagination metadata if pagination is applied
        """
        violations = self.get_compliance_violations(tenant_id, department_id, academic_year)
        
        # Calculate summary before pagination
        total_residents = len({v.get("resident_name") for v in violations})
        total_violations = len(violations)
        breakdown: Dict[str, int] = {}
        for v in violations:
            cat = v.get("rule_category", "Other")
            breakdown[cat] = breakdown.get(cat, 0) + 1
        
        # Default values for pagination
        if page is None:
            page = 1
        if page_size is None:
            page_size = 50
        
        # Apply pagination
        offset = (page - 1) * page_size
        total_pages = (total_violations + page_size - 1) // page_size if total_violations > 0 else 0
        paginated_violations = violations[offset:offset + page_size]
        
        # Build response in specified format
        result = {
            "page": page,
            "page_size": page_size,
            "total_records": total_violations,
            "total_pages": total_pages,
            "data": {
                "academic_year": academic_year,
                "department_id": department_id,
                "violations": paginated_violations,
                "total_residents_evaluated": total_residents,
                "total_violations_detected": total_violations,
                "violation_breakdown": breakdown,
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z"
            }
        }
        
        return result
    
    def generate_compliance_report(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        academic_year: str,
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Compliance report (PDF).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            user_id: User ID who generated the report
            academic_year: Academic year
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Verify department exists before creating report (to avoid FK constraint violation)
        department = self.db.query(Department).filter(
            and_(
                Department.id == department_id,
                Department.tenant_id == tenant_id
            )
        ).first()
        
        if not department:
            raise ValueError(
                f"Department with ID {department_id} not found in tenant {tenant_id}. "
                f"Please ensure the department exists in the tenant schema."
            )
        
        department_name = department.name
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="compliance",
            report_name=f"Compliance Report - {academic_year}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            
            # Get compliance violations
            violations = self.get_compliance_violations(tenant_id, department_id, academic_year)
            
            # Generate PDF file
            file_path = self.storage.get_report_path(tenant_id, department_id, report.id)
            file_name = f"compliance_{academic_year.replace('-', '_')}_{report.id}.pdf"
            full_path = self.storage.save_file(file_path, file_name)
            
            self.pdf_gen.generate_compliance_report(
                file_path=full_path,
                violations=violations,
                academic_year=academic_year,
                department_name=department_name,
                generated_by_name=generated_by_name or "System"
            )
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "pdf"
            report.report_format = "PDF"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "compliance",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": "Compliance report generated successfully"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                pass
            
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise
    
    # =====================================================
    # Resident Summary Report
    # =====================================================
    
    def get_resident_summary_data(
        self,
        tenant_id: int,
        department_id: int,
        resident_id: int,
        academic_year: str,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Build resident summary data for view mode.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            resident_id: Resident ID
            academic_year: Academic year
            page: Page number (default: 1, only applies to view mode for list sections)
            page_size: Items per page (default: 50, only applies to view mode for list sections)
            
        Returns:
            Dictionary with resident summary data, including pagination metadata for list sections if pagination is applied
        """
        self._set_schema_context(tenant_id)
        
        # Fetch resident
        resident = self.db.query(Resident).filter(
            Resident.id == resident_id,
            Resident.tenant_id == tenant_id,
            Resident.department_id == department_id
        ).first()
        if not resident:
            from fastapi import HTTPException, status
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resident not found")
        
        # Fetch blocks and assignments
        blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
        assignments = self.utils.get_assignments(tenant_id, department_id, academic_year)
        rotations = self.utils.get_rotations(tenant_id, department_id)
        rotation_map = {r["id"]: r for r in rotations}
        block_map = {b["id"]: b for b in blocks}
        
        # Filter assignments for resident
        res_assignments = [a for a in assignments if a["resident_id"] == resident_id]
        
        # Rotation history
        history: List[Dict[str, Any]] = []
        for a in res_assignments:
            block = block_map.get(a["block_id"])
            rotation = rotation_map.get(a["rotation_id"])
            rotation_name = rotation.get("name") if rotation else ""
            rotation_code = rotation.get("code") if rotation else ""
            category = self.utils._rotation_category(rotation_code)
            date_range = None
            if block and block.get("start_date") and block.get("end_date"):
                date_range = f"{block['start_date'][:10]} - {block['end_date'][:10]}"
            history.append({
                "block_number": block.get("block_number") if block else None,
                "date_range": date_range,
                "rotation_name": rotation_name or rotation_code,
                "rotation_category": category
            })
        
        # Sort by block number
        history.sort(key=lambda x: x.get("block_number", 0))
        
        # Rotation summary counts (use original full history for counts)
        # Build full history categories before pagination
        full_history_categories = []
        for a in res_assignments:
            rotation = rotation_map.get(a["rotation_id"])
            rotation_code = rotation.get("code") if rotation else ""
            category = self.utils._rotation_category(rotation_code)
            full_history_categories.append(category)
        
        # Default values for pagination
        if page is None:
            page = 1
        if page_size is None:
            page_size = 50
        
        # Apply pagination to rotation_history
        total_history_records = len(history)
        offset = (page - 1) * page_size
        total_pages = (total_history_records + page_size - 1) // page_size if total_history_records > 0 else 0
        paginated_history = history[offset:offset + page_size]
        
        def count_cat(cat: str) -> int:
            return sum(1 for h in full_history_categories if (h or "").lower() == cat.lower())
        
        rotation_summary = {
            "total_icu_blocks": count_cat("ICU"),
            "total_night_float_blocks": count_cat("Night Float"),
            "total_wards_blocks": count_cat("Wards"),
            "total_electives": count_cat("Elective"),
            "total_vacations": count_cat("Vacation"),
            "total_clinic_blocks": count_cat("Clinic"),
            "total_research_blocks": count_cat("Research"),
            "mandatory_requirements": {}
        }
        
        # Violations snapshot
        violations_q = self.db.query(Violation).filter(
            Violation.tenant_id == tenant_id,
            Violation.department_id == department_id,
            Violation.resident_id == resident_id
        ).order_by(Violation.created_at.desc())
        violations_list = violations_q.all()
        
        rule_category_map = self._get_rule_category_mapping()
        violation_types = []
        for v in violations_list:
            rule = self.db.query(Rule).filter(Rule.id == v.rule_id).first()
            if rule:
                cat = rule_category_map.get(rule.rule_code, "Other")
                if cat not in violation_types:
                    violation_types.append(cat)
        
        last_violation_at = violations_list[0].created_at.isoformat(timespec="seconds") + "Z" if violations_list else None
        
        violations_summary = {
            "total_violations": len(violations_list),
            "violation_types": violation_types,
            "last_violation_at": last_violation_at,
            "compliance_snapshot": {
                "icu_compliance": "OK" if rotation_summary["total_icu_blocks"] <= 3 else "Check",
                "duty_hours_compliance": "Unknown",
                "vacation_compliance": "Check",
                "elective_compliance": "OK"
            }
        }
        
        # Preferences
        prefs = self.db.query(Preference).filter(
            Preference.tenant_id == tenant_id,
            Preference.department_id == department_id,
            Preference.resident_id == resident_id
        ).all()
        rotation_prefs = []
        elective_prefs = []
        vacation_prefs = []
        for p in prefs:
            rotation = rotation_map.get(p.rotation_id)
            name = rotation.get("name") if rotation else ""
            entry = {"name": name, "rank": p.rank}
            rotation_prefs.append(entry)
            # Categorize preferences
            if rotation:
                code = rotation.get("code", "").upper()
                if "ELEC" in code or "ELECTIVE" in code:
                    elective_prefs.append(entry)
                elif "VAC" in code or "VACATION" in code:
                    vacation_prefs.append(entry)
        
        # Calculate preference satisfaction (simplified)
        satisfied_count = 0
        total_prefs = len(rotation_prefs)
        for pref in rotation_prefs:
            # Check if preference was assigned
            rotation_name = pref.get("name", "")
            for h in history:
                if h.get("rotation_name") == rotation_name:
                    satisfied_count += 1
                    break
        
        satisfaction_pct = (satisfied_count / total_prefs * 100) if total_prefs > 0 else 0.0
        
        preferences_summary = {
            "rotation_preferences": sorted(rotation_prefs, key=lambda x: x.get("rank", 999)),
            "elective_preferences": sorted(elective_prefs, key=lambda x: x.get("rank", 999)),
            "vacation_preferences": sorted(vacation_prefs, key=lambda x: x.get("rank", 999)),
            "preferences_satisfied": satisfied_count > 0 if total_prefs > 0 else None,
            "preference_satisfaction_pct": round(satisfaction_pct, 1)
        }
        
        # Fairness metrics
        fairness_scores = [a.get("fairness_score") for a in res_assignments if a.get("fairness_score") is not None]
        avg_fairness = sum(fairness_scores) / len(fairness_scores) if fairness_scores else None
        
        fairness_summary = {
            "elective_fairness_score": avg_fairness,
            "icu_night_float_balance": None,  # Can be calculated based on distribution
            "workload_balance_score": avg_fairness,
            "other_metrics": {}
        }
        
        # Build response in specified format
        result = {
            "page": page,
            "page_size": page_size,
            "total_records": total_history_records,
            "total_pages": total_pages,
            "data": {
                "academic_year": academic_year,
                "department_id": department_id,
                "resident_profile": {
                    "full_name": f"{resident.first_name} {resident.last_name}".strip(),
                    "pgy_level": f"PGY-{resident.pgy_level}" if resident.pgy_level else "N/A",
                    "track": resident.track,
                    "cohort": resident.cohort,
                    "total_blocks": len([a for a in res_assignments]),  # Use full count, not paginated
                    "total_completed_rotations": len([h for h in [a for a in res_assignments] if rotation_map.get(a.get("rotation_id"))])
                },
                "rotation_history": paginated_history,
                "rotation_summary": rotation_summary,
                "violations": violations_summary,
                "preferences": preferences_summary,
                "fairness": fairness_summary,
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z"
            }
        }
        
        return result
    
    def generate_resident_summary(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        resident_id: int,
        academic_year: str,
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Resident Summary report (PDF).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            user_id: User ID who generated the report
            resident_id: Resident ID
            academic_year: Academic year
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Verify department exists before creating report (to avoid FK constraint violation)
        department = self.db.query(Department).filter(
            and_(
                Department.id == department_id,
                Department.tenant_id == tenant_id
            )
        ).first()
        
        if not department:
            raise ValueError(
                f"Department with ID {department_id} not found in tenant {tenant_id}. "
                f"Please ensure the department exists in the tenant schema."
            )
        
        # Validate resident belongs to same department
        resident = self.db.query(Resident).filter(
            and_(
                Resident.id == resident_id,
                Resident.tenant_id == tenant_id,
                Resident.department_id == department_id
            )
        ).first()
        
        if not resident:
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Resident {resident_id} not found in this department"
            )
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="resident_summary",
            report_name=f"Resident Summary - {resident.first_name} {resident.last_name}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year, "resident_id": resident_id}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            # Get resident summary data
            resident_data = self.get_resident_summary_data(tenant_id, department_id, resident_id, academic_year)
            
            # Generate PDF file
            file_path = self.storage.get_report_path(tenant_id, department_id, report.id)
            file_name = f"resident_summary_{academic_year.replace('-', '_')}_{resident_id}_{report.id}.pdf"
            full_path = self.storage.save_file(file_path, file_name)
            
            self.pdf_gen.generate_resident_summary(
                file_path=full_path,
                resident_data=resident_data
            )
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "pdf"
            report.report_format = "PDF"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "resident_summary",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": "Resident Summary report generated successfully"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                pass
            
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise

    # =====================================================
    # Rotation Coverage Report
    # =====================================================
    
    def get_rotation_coverage_data(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str,
        include_capacity: bool = True,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get Rotation Coverage data in JSON format (for view mode).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            include_capacity: Include capacity information
            page: Page number (default: 1, only applies to view mode)
            page_size: Items per page (default: 50, only applies to view mode)
            
        Returns:
            Dictionary with rotation coverage data in JSON format
        """
        self._set_schema_context(tenant_id)
        
        # Get latest published/completed schedule for this academic year to filter assignments
        schedule_run = self.db.query(ScheduleRun).filter(
            and_(
                ScheduleRun.tenant_id == tenant_id,
                ScheduleRun.department_id == department_id,
                ScheduleRun.academic_year == academic_year,
                ScheduleRun.status == "COMPLETED"
            )
        ).order_by(
            ScheduleRun.published.desc(),  # Published schedules first
            ScheduleRun.published_at.desc().nulls_last(),
            ScheduleRun.completed_at.desc()
        ).first()
        
        # Load data - get all rotations for the department
        rotations = self.utils.get_rotations(tenant_id, department_id)
        blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
        
        # Get assignments - filter by schedule_run_id if available
        if schedule_run:
            # Get assignments for this specific schedule run
            assignments_query = self.db.query(Assignment).filter(
                and_(
                    Assignment.tenant_id == tenant_id,
                    Assignment.department_id == department_id,
                    Assignment.schedule_run_id == schedule_run.id
                )
            ).all()
            assignments = [
                {
                    "id": a.id,
                    "resident_id": a.resident_id,
                    "rotation_id": a.rotation_id,
                    "block_id": a.block_id,
                    "status": a.status,
                    "fairness_score": float(a.fairness_score) if a.fairness_score else None
                }
                for a in assignments_query
            ]
        else:
            # No schedule found, return empty assignments
            assignments = []
        
        # Build rotation coverage data
        rotation_coverage = []
        for rotation in rotations:
            rotation_id = rotation["id"]
            rotation_code = rotation.get("code", "")
            rotation_name = rotation.get("name", "")
            min_capacity = rotation.get("min_capacity")
            max_capacity = rotation.get("max_capacity")
            
            # Get assignments for this rotation
            rotation_assignments = [a for a in assignments if a.get("rotation_id") == rotation_id]
            
            # Build block coverage
            block_coverage = []
            for block in sorted(blocks, key=lambda x: x.get("block_number", 0)):
                block_id = block["id"]
                block_assignments = [a for a in rotation_assignments if a.get("block_id") == block_id]
                assigned_count = len(block_assignments)
                
                # Determine coverage status
                required_coverage = min_capacity if min_capacity else 1
                if max_capacity and assigned_count > max_capacity:
                    coverage_status = 'Over'
                elif assigned_count < required_coverage:
                    coverage_status = 'Under'
                else:
                    coverage_status = 'Adequate'
                
                block_coverage.append({
                    "block_id": block_id,
                    "block_number": block.get("block_number", 0),
                    "academic_year": block.get("academic_year", ""),
                    "start_date": block.get("start_date"),  # Already ISO format string from get_blocks()
                    "end_date": block.get("end_date"),  # Already ISO format string from get_blocks()
                    "assigned_residents": assigned_count,
                    "required_coverage": required_coverage,
                    "max_capacity": max_capacity,
                    "coverage_status": coverage_status
                })
            
            # Calculate summary statistics
            blocks_adequate = sum(1 for bc in block_coverage if bc["coverage_status"] == "Adequate")
            blocks_under = sum(1 for bc in block_coverage if bc["coverage_status"] == "Under")
            blocks_over = sum(1 for bc in block_coverage if bc["coverage_status"] == "Over")
            
            rotation_coverage.append({
                "rotation_id": rotation_id,
                "rotation_code": rotation_code,
                "rotation_name": rotation_name,
                "min_capacity": min_capacity,
                "max_capacity": max_capacity,
                "blocks": block_coverage,
                "total_blocks": len(block_coverage),
                "blocks_with_adequate_coverage": blocks_adequate,
                "blocks_under_coverage": blocks_under,
                "blocks_over_capacity": blocks_over,
                "overall_coverage_status": "Adequate" if blocks_under == 0 and blocks_over == 0 else ("Over" if blocks_over > blocks_under else "Under")
            })
        
        # Apply pagination if requested
        if page and page_size:
            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size
            paginated_data = rotation_coverage[start_idx:end_idx]
            total_records = len(rotation_coverage)
            total_pages = (total_records + page_size - 1) // page_size
            
            return {
                "page": page,
                "page_size": page_size,
                "total_records": total_records,
                "total_pages": total_pages,
                "data": {
                    "rotations": paginated_data,
                    "academic_year": academic_year,
                    "department_id": department_id,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
        else:
            return {
                "data": {
                    "rotations": rotation_coverage,
                    "academic_year": academic_year,
                    "department_id": department_id,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
    
    def generate_rotation_coverage(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        academic_year: str,
        include_capacity: bool = True,
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Rotation Coverage Excel report.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            user_id: User ID who generated the report
            academic_year: Academic year
            include_capacity: Include capacity information
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Verify department exists
        department = self.db.query(Department).filter(
            and_(
                Department.id == department_id,
                Department.tenant_id == tenant_id
            )
        ).first()
        
        if not department:
            raise ValueError(
                f"Department with ID {department_id} not found in tenant {tenant_id}."
            )
        
        department_name = department.name
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="rotation_coverage",
            report_name=f"Rotation Coverage - {academic_year}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            # Get latest published/completed schedule for this academic year to filter assignments
            schedule_run = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.academic_year == academic_year,
                    ScheduleRun.status == "COMPLETED"
                )
            ).order_by(
                ScheduleRun.published.desc(),  # Published schedules first
                ScheduleRun.published_at.desc().nulls_last(),
                ScheduleRun.completed_at.desc()
            ).first()
            
            # Load data - get all rotations for the department
            rotations = self.utils.get_rotations(tenant_id, department_id)
            blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
            residents = self.utils.get_residents(tenant_id, department_id, academic_year)
            
            # Get assignments - filter by schedule_run_id if available
            if schedule_run:
                assignments_query = self.db.query(Assignment).filter(
                    and_(
                        Assignment.tenant_id == tenant_id,
                        Assignment.department_id == department_id,
                        Assignment.schedule_run_id == schedule_run.id
                    )
                ).all()
                assignments = [
                    {
                        "id": a.id,
                        "resident_id": a.resident_id,
                        "rotation_id": a.rotation_id,
                        "block_id": a.block_id,
                        "status": a.status,
                        "fairness_score": float(a.fairness_score) if a.fairness_score else None
                    }
                    for a in assignments_query
                ]
            else:
                assignments = []
            
            # Create resident lookup
            resident_map = {r["id"]: r for r in residents}
            
            # Build rotation coverage data for Excel
            rotation_coverage_data = []
            for rotation in rotations:
                rotation_id = rotation["id"]
                rotation_assignments = [a for a in assignments if a.get("rotation_id") == rotation_id]
                
                block_coverage_items = []
                for block in sorted(blocks, key=lambda x: x.get("block_number", 0)):
                    block_id = block["id"]
                    block_assignments = [a for a in rotation_assignments if a.get("block_id") == block_id]
                    
                    # Get resident details
                    resident_details = []
                    for assignment in block_assignments:
                        resident_id = assignment.get("resident_id")
                        resident = resident_map.get(resident_id)
                        if resident:
                            resident_details.append({
                                "resident_id": resident_id,
                                "name": f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip(),
                                "pgy_level": resident.get("pgy_level")
                            })
                    
                    block_coverage_items.append({
                        "block": block,
                        "assignments": block_assignments,
                        "residents": resident_details
                    })
                
                rotation_coverage_data.append({
                    "rotation": rotation,
                    "block_coverage": block_coverage_items
                })
            
            # Generate Excel file
            file_name = f"rotation_coverage_{academic_year.replace('-', '_')}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
            report_id = int(datetime.utcnow().timestamp())  # Use timestamp as temp report ID
            file_path = self.storage.get_report_path(tenant_id, department_id, report_id)
            full_path = self.storage.save_file(file_path, file_name)
            
            # Format coverage data for Excel generator
            coverage_data = {
                "rotations": []
            }
            for rotation in rotations:
                rotation_id = rotation["id"]
                rotation_coverage_item = next((rc for rc in rotation_coverage_data if rc["rotation"]["id"] == rotation_id), None)
                if rotation_coverage_item:
                    block_coverage = []
                    for bc_item in rotation_coverage_item["block_coverage"]:
                        block = bc_item["block"]
                        block_coverage.append({
                            "block_number": block.get("block_number", 0),
                            "assigned_count": len(bc_item["assignments"]),
                            "min_capacity": rotation.get("min_capacity"),
                            "max_capacity": rotation.get("max_capacity"),
                            "available_slots": (rotation.get("max_capacity") or 0) - len(bc_item["assignments"]) if rotation.get("max_capacity") else None,
                            "is_under_capacity": len(bc_item["assignments"]) < (rotation.get("min_capacity") or 1),
                            "is_over_capacity": rotation.get("max_capacity") and len(bc_item["assignments"]) > rotation.get("max_capacity")
                        })
                    
                    coverage_data["rotations"].append({
                        "rotation_code": rotation.get("code", ""),
                        "rotation_name": rotation.get("name", ""),
                        "total_assignments": sum(len(bc["assignments"]) for bc in rotation_coverage_item["block_coverage"]),
                        "blocks_covered": len(rotation_coverage_item["block_coverage"]),
                        "block_coverage": block_coverage
                    })
            
            self.excel_gen.generate_rotation_coverage(
                file_path=full_path,
                coverage_data=coverage_data,
                academic_year=academic_year,
                department_name=department_name,
                generated_by_name=generated_by_name or "System"
            )
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "xlsx"
            report.report_format = "EXCEL"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "rotation_coverage",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": "Rotation Coverage report generated successfully"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                pass
            
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise

    # =====================================================
    # Schedule Report
    # =====================================================
    
    def get_schedule_data(
        self,
        tenant_id: int,
        department_id: int,
        schedule_run_id: Optional[int] = None,
        academic_year: Optional[str] = None,
        include_violations: bool = False,
        include_fairness: bool = False,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get Schedule data in JSON format (for view mode).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            schedule_run_id: Optional schedule run ID (uses latest published if not provided)
            academic_year: Optional academic year (used if schedule_run_id not provided)
            include_violations: Include violations in report
            include_fairness: Include fairness metrics
            page: Page number (default: 1, only applies to view mode)
            page_size: Items per page (default: 50, only applies to view mode)
            
        Returns:
            Dictionary with schedule data in JSON format
        """
        self._set_schema_context(tenant_id)
        
        # Get schedule run
        if schedule_run_id:
            schedule_run = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.id == schedule_run_id,
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id
                )
            ).first()
        else:
            # Get latest published schedule first, or latest completed if no published
            base_query = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            )
            if academic_year:
                base_query = base_query.filter(ScheduleRun.academic_year == academic_year)
            
            # Try to get published schedule first
            published_schedule = base_query.filter(
                ScheduleRun.published == True
            ).order_by(
                ScheduleRun.id.desc()
            ).first()
            
            if published_schedule:
                schedule_run = published_schedule
            else:
                # Fall back to latest completed schedule (order by id if completed_at is null)
                schedule_run = base_query.order_by(
                    ScheduleRun.id.desc()
                ).first()
        
        if not schedule_run:
            raise ValueError(f"No COMPLETED schedule found. Tenant: {tenant_id}, Dept: {department_id}, Year: {academic_year}")
        
        # Load data
        residents = self.utils.get_residents(tenant_id, department_id, schedule_run.academic_year)
        blocks = self.utils.get_blocks(tenant_id, department_id, schedule_run.academic_year)
        rotations = self.utils.get_rotations(tenant_id, department_id)
        
        # Get assignments for this specific schedule run
        assignments_query = self.db.query(Assignment).filter(
            and_(
                Assignment.tenant_id == tenant_id,
                Assignment.department_id == department_id,
                Assignment.schedule_run_id == schedule_run.id
            )
        ).all()
        
        assignments = [
            {
                "id": a.id,
                "resident_id": a.resident_id,
                "rotation_id": a.rotation_id,
                "block_id": a.block_id,
                "status": a.status,
                "fairness_score": float(a.fairness_score) if a.fairness_score else None
            }
            for a in assignments_query
        ]
        
        # Create lookups
        rotation_map = {r["id"]: r for r in rotations}
        block_map = {b["id"]: b for b in blocks}
        resident_map = {r["id"]: r for r in residents}
        
        # Build schedule data
        schedule_data = {
            "schedule_run_id": schedule_run.id,
            "academic_year": schedule_run.academic_year,
            "status": schedule_run.status,
            "fairness_score": schedule_run.fairness_score,
            "total_assignments": schedule_run.total_assignments,
            "total_violations": schedule_run.total_violations,
            "critical_violations": schedule_run.critical_violations,
            "created_at": schedule_run.created_at.isoformat() if schedule_run.created_at else None,
            "completed_at": schedule_run.completed_at.isoformat() if schedule_run.completed_at else None,
            "published": schedule_run.published_at.isoformat() if schedule_run.published_at else None,
            "is_published": schedule_run.published
        }
        
        # Build resident assignments
        resident_assignments = []
        for resident in residents:
            resident_id = resident["id"]
            resident_assigns = [a for a in assignments if a.get("resident_id") == resident_id]
            
            assignments_dict = {}
            for block in sorted(blocks, key=lambda x: x.get("block_number", 0)):
                block_id = block["id"]
                block_assign = next((a for a in resident_assigns if a.get("block_id") == block_id), None)
                if block_assign:
                    rotation_id = block_assign.get("rotation_id")
                    rotation = rotation_map.get(rotation_id, {})
                    assignments_dict[f"block_{block.get('block_number', 0)}"] = rotation.get("code", "")
            
            resident_data = {
                "resident_id": resident_id,
                "name": f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip(),
                "pgy": str(resident.get("pgy_level", "")),
                "track": resident.get("track"),
                "cohort": resident.get("cohort", ""),
                "assignments": assignments_dict
            }
            
            if include_fairness:
                fairness_scores = [a.get("fairness_score") for a in resident_assigns if a.get("fairness_score") is not None]
                if fairness_scores:
                    resident_data["fairness_score"] = round(sum(fairness_scores) / len(fairness_scores), 2)
            
            if include_violations:
                # Join with Rule table to get rule_code
                violations_query = self.db.query(Violation, Rule).join(
                    Rule, Violation.rule_id == Rule.id
                ).filter(
                    and_(
                        Violation.resident_id == resident_id,
                        Violation.tenant_id == tenant_id,
                        Violation.department_id == department_id,
                        Violation.schedule_run_id == schedule_run.id,
                        Violation.resolved == False
                    )
                ).all()
                resident_data["violations_count"] = len(violations_query)
                if violations_query:
                    resident_data["violations"] = [
                        {
                            "rule_code": rule.rule_code if rule else None,
                            "severity": violation.severity,
                            "description": violation.message
                        }
                        for violation, rule in violations_query
                    ]
            
            resident_assignments.append(resident_data)
        
        # Apply pagination if requested
        if page and page_size:
            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size
            paginated_data = resident_assignments[start_idx:end_idx]
            total_records = len(resident_assignments)
            total_pages = (total_records + page_size - 1) // page_size
            
            return {
                "page": page,
                "page_size": page_size,
                "total_records": total_records,
                "total_pages": total_pages,
                "data": {
                    **schedule_data,
                    "residents": paginated_data,
                    "department_id": department_id,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
        else:
            return {
                "data": {
                    **schedule_data,
                    "residents": resident_assignments,
                    "department_id": department_id,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
    
    def generate_schedule_report(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        schedule_run_id: Optional[int] = None,
        academic_year: Optional[str] = None,
        include_violations: bool = False,
        include_fairness: bool = False,
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Schedule Excel report.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            user_id: User ID who generated the report
            schedule_run_id: Optional schedule run ID (uses latest published if not provided)
            academic_year: Optional academic year (used if schedule_run_id not provided)
            include_violations: Include violations in report
            include_fairness: Include fairness metrics
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Verify department exists
        department = self.db.query(Department).filter(
            and_(
                Department.id == department_id,
                Department.tenant_id == tenant_id
            )
        ).first()
        
        if not department:
            raise ValueError(
                f"Department with ID {department_id} not found in tenant {tenant_id}."
            )
        
        department_name = department.name
        
        # Get schedule run
        if schedule_run_id:
            schedule_run = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.id == schedule_run_id,
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            ).first()
        else:
            # Get latest published schedule first, or latest completed if no published
            base_query = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            )
            if academic_year:
                base_query = base_query.filter(ScheduleRun.academic_year == academic_year)
            
            # Try to get published schedule first
            published_schedule = base_query.filter(
                ScheduleRun.published == True
            ).order_by(
                ScheduleRun.id.desc()
            ).first()
            
            if published_schedule:
                schedule_run = published_schedule
            else:
                # Fall back to latest completed schedule (order by id if completed_at is null)
                schedule_run = base_query.order_by(
                    ScheduleRun.id.desc()
                ).first()
        
        if not schedule_run:
            raise ValueError(f"No COMPLETED schedule found. Tenant: {tenant_id}, Dept: {department_id}, Year: {academic_year}")
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="schedule",
            report_name=f"Schedule - {schedule_run.academic_year}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"schedule_run_id": schedule_run.id, "academic_year": schedule_run.academic_year}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            # Load data
            residents = self.utils.get_residents(tenant_id, department_id, schedule_run.academic_year)
            blocks = self.utils.get_blocks(tenant_id, department_id, schedule_run.academic_year)
            rotations = self.utils.get_rotations(tenant_id, department_id)
            
            # Get assignments for this specific schedule run
            assignments_query = self.db.query(Assignment).filter(
                and_(
                    Assignment.tenant_id == tenant_id,
                    Assignment.department_id == department_id,
                    Assignment.schedule_run_id == schedule_run.id
                )
            ).all()
            
            assignments = [
                {
                    "id": a.id,
                    "resident_id": a.resident_id,
                    "rotation_id": a.rotation_id,
                    "block_id": a.block_id,
                    "status": a.status,
                    "fairness_score": float(a.fairness_score) if a.fairness_score else None
                }
                for a in assignments_query
            ]
            
            # Create rotation lookup
            rotation_map = {r["id"]: r["code"] for r in rotations}
            
            # Create assignment map: (resident_id, block_id) -> rotation_code
            assignment_map = {}
            for assignment in assignments:
                key = (assignment["resident_id"], assignment["block_id"])
                rotation_code = rotation_map.get(assignment.get("rotation_id"), "")
                assignment_map[key] = rotation_code
            
            # Get violations if requested
            violations_data = None
            if include_violations:
                # Join with Rule table to get rule_code
                violations_query = self.db.query(Violation, Rule).join(
                    Rule, Violation.rule_id == Rule.id
                ).filter(
                    and_(
                        Violation.tenant_id == tenant_id,
                        Violation.department_id == department_id,
                        Violation.schedule_run_id == schedule_run.id,
                        Violation.resolved == False
                    )
                ).all()
                violations_data = [
                    {
                        "resident_id": violation.resident_id,
                        "rule_code": rule.rule_code if rule else None,
                        "severity": violation.severity,
                        "description": violation.message
                    }
                    for violation, rule in violations_query
                ]
            
            # Generate Excel file
            file_name = f"schedule_{schedule_run.academic_year.replace('-', '_')}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
            report_id = int(datetime.utcnow().timestamp())  # Use timestamp as temp report ID
            file_path = self.storage.get_report_path(tenant_id, department_id, report_id)
            full_path = self.storage.save_file(file_path, file_name)
            
            # Format schedule data for Excel generator
            # Group residents by cohort
            cohorts_dict = {}
            for resident in residents:
                cohort = resident.get("cohort", "Unknown")
                if cohort not in cohorts_dict:
                    cohorts_dict[cohort] = []
                cohorts_dict[cohort].append({
                    "resident_id": resident["id"],
                    "name": f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip(),
                    "pgy": str(resident.get("pgy_level", "")),
                    "track": resident.get("track"),
                    "assignments": {}
                })
            
            # Add assignments to residents
            for (resident_id, block_id), rotation_code in assignment_map.items():
                block = next((b for b in blocks if b["id"] == block_id), None)
                if block:
                    block_num = block.get("block_number", 0)
                    for cohort, cohort_residents in cohorts_dict.items():
                        for resident in cohort_residents:
                            if resident["resident_id"] == resident_id:
                                resident["assignments"][f"block_{block_num}"] = rotation_code
                                break
            
            schedule_data = {
                "schedule_id": schedule_run.id,
                "academic_year": schedule_run.academic_year,
                "blocks": [{"block_number": b.get("block_number", 0), "id": b["id"]} for b in sorted(blocks, key=lambda x: x.get("block_number", 0))],
                "cohorts": [{"cohort": cohort, "residents": residents_list} for cohort, residents_list in cohorts_dict.items()]
            }
            
            self.excel_gen.generate_schedule_report(
                file_path=full_path,
                schedule_data=schedule_data,
                department_name=department_name,
                generated_by_name=generated_by_name or "System"
            )
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "xlsx"
            report.report_format = "EXCEL"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "schedule",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": "Schedule report generated successfully"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                pass
            
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise

    # =====================================================
    # Custom Report
    # =====================================================
    
    def get_custom_report_data(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str,
        report_config: Dict[str, Any],
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get Custom Report data in JSON format (for view mode).
        
        Supported report_type values:
        - 'callouts': Callout/absence tracking - who declined shifts
        - 'overworked': Residents exceeding target hours/blocks
        - 'underworked': Residents below target hours/blocks
        - 'compensation': Workload balance and compensation tracking
        - 'understaffed': Departments/rotations with staffing gaps
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            report_config: Custom report configuration with:
                - report_type: One of the above types
                - time_period: 'today', 'weekly', 'monthly', 'yearly'
                - filters: Additional filters (pgy_levels, cohorts, rotation_ids)
            page: Page number (default: 1, only applies to view mode)
            page_size: Items per page (default: 50, only applies to view mode)
            
        Returns:
            Dictionary with custom report data in JSON format
        """
        self._set_schema_context(tenant_id)
        
        # Extract configuration
        report_type = report_config.get("report_type", "overworked")
        time_period = report_config.get("time_period", "weekly")
        filters = report_config.get("filters", {})
        
        # Load base data
        residents = self.utils.get_residents(tenant_id, department_id, academic_year)
        blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
        rotations = self.utils.get_rotations(tenant_id, department_id)
        assignments = self.utils.get_assignments(tenant_id, department_id, academic_year)
        
        # Apply filters
        if filters.get("pgy_levels"):
            residents = [r for r in residents if str(r.get("pgy_level", "")) in [str(p) for p in filters["pgy_levels"]]]
        if filters.get("cohorts"):
            # Normalize cohorts to uppercase for case-insensitive comparison
            filter_cohorts_upper = [str(c).upper() for c in filters["cohorts"]]
            residents = [r for r in residents if (r.get("cohort", "") or "").upper() in filter_cohorts_upper]
        
        # Create lookup maps
        resident_map = {r["id"]: r for r in residents}
        rotation_map = {r["id"]: r for r in rotations}
        block_map = {b["id"]: b for b in blocks}
        
        # Calculate workload per resident
        resident_workload = {}
        for resident in residents:
            resident_workload[resident["id"]] = {
                "resident_id": resident["id"],
                "name": f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip(),
                "pgy": resident.get("pgy_level"),
                "cohort": resident.get("cohort", ""),
                "total_blocks": 0,
                "night_blocks": 0,
                "icu_blocks": 0,
                "clinic_blocks": 0,
                "vacation_blocks": 0,
                "elective_blocks": 0,
                "assignments": []
            }
        
        # Count assignments
        night_codes = ["HOSPN", "TELEN", "GMFN", "ICUN", "T3NIGHTS"]
        icu_codes = ["ICU", "ICUN", "ICUD", "CCM", "CCU"]
        clinic_codes = ["CLINIC"]
        vacation_codes = ["VAC", "VACATION"]
        
        for assignment in assignments:
            res_id = assignment.get("resident_id")
            if res_id not in resident_workload:
                continue
            
            rotation = rotation_map.get(assignment.get("rotation_id"), {})
            rotation_code = rotation.get("code", "")
            
            resident_workload[res_id]["total_blocks"] += 1
            resident_workload[res_id]["assignments"].append({
                "block_id": assignment.get("block_id"),
                "rotation_code": rotation_code
            })
            
            if rotation_code in night_codes:
                resident_workload[res_id]["night_blocks"] += 1
            if rotation_code in icu_codes:
                resident_workload[res_id]["icu_blocks"] += 1
            if rotation_code in clinic_codes:
                resident_workload[res_id]["clinic_blocks"] += 1
            if rotation_code in vacation_codes:
                resident_workload[res_id]["vacation_blocks"] += 1
            if rotation.get("is_elective"):
                resident_workload[res_id]["elective_blocks"] += 1
        
        # Generate report based on type
        custom_data = []
        report_title = ""
        
        if report_type == "callouts":
            # Callout tracking - placeholder since we don't have callout data
            report_title = "Callout Report"
            custom_data = [{
                "message": "Callout tracking requires a separate callouts table to be implemented.",
                "suggestion": "Track callouts with resident_id, date, reason, approved status"
            }]
        
        elif report_type == "overworked":
            # Residents exceeding target workload
            report_title = "Overworked Residents"
            target_blocks = len(blocks)  # Expected: 1 block per block period
            for res_id, workload in resident_workload.items():
                # Consider overworked if > 26 blocks or > 3 night blocks or > 3 ICU blocks
                is_overworked = (
                    workload["total_blocks"] > target_blocks or
                    workload["night_blocks"] > 3 or
                    workload["icu_blocks"] > 3
                )
                if is_overworked:
                    custom_data.append({
                        "resident_id": res_id,
                        "name": workload["name"],
                        "pgy": workload["pgy"],
                        "cohort": workload["cohort"],
                        "total_blocks": workload["total_blocks"],
                        "night_blocks": workload["night_blocks"],
                        "icu_blocks": workload["icu_blocks"],
                        "overwork_reason": self._get_overwork_reason(workload, target_blocks),
                        "excess_blocks": workload["total_blocks"] - target_blocks
                    })
        
        elif report_type == "underworked":
            # Residents below target workload
            report_title = "Underworked Residents"
            target_blocks = len(blocks)
            for res_id, workload in resident_workload.items():
                # Consider underworked if < 24 blocks (accounting for vacation)
                min_expected = target_blocks - 2  # Allow 2 vacation blocks
                is_underworked = workload["total_blocks"] < min_expected
                if is_underworked:
                    custom_data.append({
                        "resident_id": res_id,
                        "name": workload["name"],
                        "pgy": workload["pgy"],
                        "cohort": workload["cohort"],
                        "total_blocks": workload["total_blocks"],
                        "vacation_blocks": workload["vacation_blocks"],
                        "shortage_blocks": min_expected - workload["total_blocks"],
                        "expected_blocks": min_expected
                    })
        
        elif report_type == "compensation":
            # Workload balance/compensation view
            report_title = "Workload Compensation Report"
            target_blocks = len(blocks)
            avg_night = sum(w["night_blocks"] for w in resident_workload.values()) / max(len(resident_workload), 1)
            avg_icu = sum(w["icu_blocks"] for w in resident_workload.values()) / max(len(resident_workload), 1)
            
            for res_id, workload in resident_workload.items():
                balance_status = "Balanced"
                if workload["total_blocks"] > target_blocks:
                    balance_status = "Overworked"
                elif workload["total_blocks"] < target_blocks - 2:
                    balance_status = "Underworked"
                
                custom_data.append({
                    "resident_id": res_id,
                    "name": workload["name"],
                    "pgy": workload["pgy"],
                    "cohort": workload["cohort"],
                    "total_blocks": workload["total_blocks"],
                    "night_blocks": workload["night_blocks"],
                    "icu_blocks": workload["icu_blocks"],
                    "clinic_blocks": workload["clinic_blocks"],
                    "vacation_blocks": workload["vacation_blocks"],
                    "elective_blocks": workload["elective_blocks"],
                    "night_vs_avg": round(workload["night_blocks"] - avg_night, 1),
                    "icu_vs_avg": round(workload["icu_blocks"] - avg_icu, 1),
                    "balance_status": balance_status
                })
        
        elif report_type == "understaffed":
            # Rotations/departments with staffing gaps
            report_title = f"Understaffed Report ({time_period.capitalize()})"
            
            # Count assignments per rotation per block
            rotation_coverage = {}
            for rotation in rotations:
                rot_id = rotation["id"]
                rotation_coverage[rot_id] = {
                    "rotation_id": rot_id,
                    "rotation_code": rotation.get("code", ""),
                    "rotation_name": rotation.get("name", ""),
                    "min_capacity": rotation.get("min_capacity") or 0,
                    "max_capacity": rotation.get("max_capacity") or 0,
                    "block_coverage": {}
                }
                for block in blocks:
                    rotation_coverage[rot_id]["block_coverage"][block["id"]] = 0
            
            for assignment in assignments:
                rot_id = assignment.get("rotation_id")
                block_id = assignment.get("block_id")
                if rot_id in rotation_coverage and block_id in rotation_coverage[rot_id]["block_coverage"]:
                    rotation_coverage[rot_id]["block_coverage"][block_id] += 1
            
            # Find understaffed rotations
            for rot_id, coverage in rotation_coverage.items():
                min_cap = coverage["min_capacity"]
                if min_cap == 0:
                    continue  # Skip rotations without min capacity
                
                understaffed_blocks = []
                for block_id, count in coverage["block_coverage"].items():
                    if count < min_cap:
                        block = block_map.get(block_id, {})
                        understaffed_blocks.append({
                            "block_id": block_id,
                            "block_number": block.get("block_number", 0),
                            "assigned": count,
                            "needed": min_cap,
                            "shortage": min_cap - count
                        })
                
                if understaffed_blocks:
                    custom_data.append({
                        "rotation_id": rot_id,
                        "rotation_code": coverage["rotation_code"],
                        "rotation_name": coverage["rotation_name"],
                        "min_capacity": min_cap,
                        "understaffed_blocks": len(understaffed_blocks),
                        "total_shortage": sum(b["shortage"] for b in understaffed_blocks),
                        "blocks": understaffed_blocks
                    })
        
        else:
            # Default: return basic workload summary
            report_title = "Workload Summary"
            custom_data = list(resident_workload.values())
        
        # Apply pagination if requested
        if page and page_size:
            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size
            paginated_data = custom_data[start_idx:end_idx]
            total_records = len(custom_data)
            total_pages = (total_records + page_size - 1) // page_size
            
            return {
                "page": page,
                "page_size": page_size,
                "total_records": total_records,
                "total_pages": total_pages,
                "data": {
                    "report_title": report_title,
                    "report_type": report_type,
                    "time_period": time_period,
                    "report_data": paginated_data,
                    "academic_year": academic_year,
                    "department_id": department_id,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
        else:
            return {
                "data": {
                    "report_title": report_title,
                    "report_type": report_type,
                    "time_period": time_period,
                    "report_data": custom_data,
                    "academic_year": academic_year,
                    "department_id": department_id,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
    
    def _get_overwork_reason(self, workload: Dict, target_blocks: int) -> str:
        """Helper to determine overwork reason"""
        reasons = []
        if workload["total_blocks"] > target_blocks:
            reasons.append(f"Total blocks ({workload['total_blocks']}) exceeds target ({target_blocks})")
        if workload["night_blocks"] > 3:
            reasons.append(f"Night blocks ({workload['night_blocks']}) exceeds max (3)")
        if workload["icu_blocks"] > 3:
            reasons.append(f"ICU blocks ({workload['icu_blocks']}) exceeds max (3)")
        return "; ".join(reasons) if reasons else "Unknown"
    
    def generate_custom_report(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        academic_year: str,
        report_config: Dict[str, Any],
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Custom Report (Excel or PDF).
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            user_id: User ID who generated the report
            academic_year: Academic year
            report_config: Custom report configuration (filters, columns, format, etc.)
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Verify department exists
        department = self.db.query(Department).filter(
            and_(
                Department.id == department_id,
                Department.tenant_id == tenant_id
            )
        ).first()
        
        if not department:
            raise ValueError(
                f"Department with ID {department_id} not found in tenant {tenant_id}."
            )
        
        department_name = department.name
        
        # Determine output format
        output_format = report_config.get("output_format", "excel")
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="custom",
            report_name=f"Custom Report - {academic_year}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year, "report_config": report_config}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            # Get data using the same logic as get_custom_report_data
            data_result = self.get_custom_report_data(
                tenant_id=tenant_id,
                department_id=department_id,
                academic_year=academic_year,
                report_config=report_config,
                page=None,
                page_size=None
            )
            
            custom_data = data_result["data"]["report_data"]
            
            # Generate file
            if output_format.lower() == "pdf":
                file_name = f"custom_report_{academic_year.replace('-', '_')}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
                report_id = int(datetime.utcnow().timestamp())  # Use timestamp as temp report ID
                file_path = self.storage.get_report_path(tenant_id, department_id, report_id)
                full_path = self.storage.save_file(file_path, file_name)
                
                self.pdf_gen.generate_custom_report(
                    file_path=full_path,
                    data=custom_data,
                    report_config=report_config,
                    academic_year=academic_year,
                    department_name=department_name,
                    generated_by_name=generated_by_name or "System"
                )
                
                file_format = "pdf"
                report_format = "PDF"
            else:
                # Excel format
                file_name = f"custom_report_{academic_year.replace('-', '_')}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
                report_id = int(datetime.utcnow().timestamp())  # Use timestamp as temp report ID
                file_path = self.storage.get_report_path(tenant_id, department_id, report_id)
                full_path = self.storage.save_file(file_path, file_name)
                
                self.excel_gen.generate_custom_report(
                    file_path=full_path,
                    custom_data=custom_data,  # Pass the list directly
                    report_config=report_config,
                    academic_year=academic_year,
                    department_name=department_name,
                    generated_by_name=generated_by_name or "System"
                )
                
                file_format = "xlsx"
                report_format = "EXCEL"
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = file_format
            report.report_format = report_format
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "custom",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": f"Custom report generated successfully ({output_format.upper()})"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                pass
            
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise

    # =====================================================
    # Hospital-Wide Report
    # =====================================================
    
    def get_hospital_wide_data(
        self,
        tenant_id: int,
        academic_year: str,
        include_all_departments: bool = True,
        department_ids: Optional[List[int]] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get Hospital-Wide data in JSON format (for view mode).
        
        Args:
            tenant_id: Tenant ID
            academic_year: Academic year
            include_all_departments: Include all departments (if user has access)
            department_ids: Optional list of department IDs to filter
            page: Page number (default: 1, only applies to view mode)
            page_size: Items per page (default: 50, only applies to view mode)
            
        Returns:
            Dictionary with hospital-wide data in JSON format
        """
        self._set_schema_context(tenant_id)
        
        # Get departments
        if department_ids:
            departments = self.db.query(Department).filter(
                and_(
                    Department.tenant_id == tenant_id,
                    Department.id.in_(department_ids)
                )
            ).all()
        elif include_all_departments:
            departments = self.db.query(Department).filter(
                Department.tenant_id == tenant_id
            ).all()
        else:
            departments = []
        
        # Build hospital-wide data
        department_data = []
        for dept in departments:
            dept_id = dept.id
            
            # Get schedule runs for this department - prioritize published schedules
            schedule_runs = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == dept_id,
                    ScheduleRun.academic_year == academic_year,
                    ScheduleRun.status == "COMPLETED"
                )
            ).order_by(
                ScheduleRun.published.desc(),  # Published schedules first (True > False)
                ScheduleRun.published_at.desc().nulls_last(),  # Then by published_at
                ScheduleRun.completed_at.desc()  # Finally by completed_at
            ).all()
            
            # Get statistics
            total_residents = self.db.query(Resident).filter(
                and_(
                    Resident.tenant_id == tenant_id,
                    Resident.department_id == dept_id,
                    Resident.status == "Active"
                )
            ).count()
            
            total_rotations = self.db.query(Rotation).filter(
                and_(
                    Rotation.tenant_id == tenant_id,
                    Rotation.department_id == dept_id,
                    Rotation.status == "Active"
                )
            ).count()
            
            # Calculate aggregate statistics from schedule runs
            total_violations = sum(sr.total_violations or 0 for sr in schedule_runs)
            total_critical_violations = sum(sr.critical_violations or 0 for sr in schedule_runs)
            avg_fairness_score = None
            fairness_scores = [sr.fairness_score for sr in schedule_runs if sr.fairness_score is not None]
            if fairness_scores:
                avg_fairness_score = round(sum(fairness_scores) / len(fairness_scores), 2)
            
            department_data.append({
                "department_id": dept_id,
                "department_name": dept.name,
                "total_residents": total_residents,
                "total_rotations": total_rotations,
                "total_schedules": len(schedule_runs),
                "total_violations": total_violations,
                "total_critical_violations": total_critical_violations,
                "average_fairness_score": avg_fairness_score,
                "latest_schedule": {
                    "schedule_run_id": schedule_runs[0].id,
                    "academic_year": schedule_runs[0].academic_year,
                    "status": schedule_runs[0].status,
                    "fairness_score": schedule_runs[0].fairness_score,
                    "completed_at": schedule_runs[0].completed_at.isoformat() if schedule_runs[0].completed_at else None
                } if schedule_runs else None
            })
        
        # Apply pagination if requested
        if page and page_size:
            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size
            paginated_data = department_data[start_idx:end_idx]
            total_records = len(department_data)
            total_pages = (total_records + page_size - 1) // page_size
            
            return {
                "page": page,
                "page_size": page_size,
                "total_records": total_records,
                "total_pages": total_pages,
                "data": {
                    "departments": paginated_data,
                    "academic_year": academic_year,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
        else:
            return {
                "data": {
                    "departments": department_data,
                    "academic_year": academic_year,
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
    
    def generate_hospital_wide(
        self,
        tenant_id: int,
        user_id: Optional[int],
        academic_year: str,
        include_all_departments: bool = True,
        department_ids: Optional[List[int]] = None,
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Hospital-Wide Excel report.
        
        Args:
            tenant_id: Tenant ID
            user_id: User ID who generated the report
            academic_year: Academic year
            include_all_departments: Include all departments (if user has access)
            department_ids: Optional list of department IDs to filter
            generated_by_name: Name of person who generated the report
            
        Returns:
            Dictionary with report information
        """
        self._set_schema_context(tenant_id)
        
        # Get data using the same logic as get_hospital_wide_data
        data_result = self.get_hospital_wide_data(
            tenant_id=tenant_id,
            academic_year=academic_year,
            include_all_departments=include_all_departments,
            department_ids=department_ids,
            page=None,
            page_size=None
        )
        
        department_data = data_result["data"]["departments"]
        
        # For hospital-wide, use first department_id or get first from data
        report_dept_id = None
        if department_ids and len(department_ids) > 0:
            report_dept_id = department_ids[0]
        elif department_data and len(department_data) > 0:
            report_dept_id = department_data[0].get("department_id", 1)
        else:
            report_dept_id = 1  # Default fallback
        
        # Create report record
        report = Report(
            tenant_id=tenant_id,
            department_id=report_dept_id,
            report_type="hospital_wide",
            report_name=f"Hospital-Wide - {academic_year}",
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year, "department_ids": department_ids}
        )
        self.db.add(report)
        self.db.flush()
        
        # Store report_id before try block (needed if exception occurs and we need to update status after rollback)
        report_id = report.id
        
        try:
            # Generate Excel file
            file_name = f"hospital_wide_{academic_year.replace('-', '_')}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
            report_id = int(datetime.utcnow().timestamp())  # Use timestamp as temp report ID
            # Use first department_id or 0 for hospital-wide reports
            dept_id_for_path = department_ids[0] if department_ids else 0
            file_path = self.storage.get_report_path(tenant_id, dept_id_for_path, report_id)
            full_path = self.storage.save_file(file_path, file_name)
            
            self.excel_gen.generate_hospital_wide(
                file_path=full_path,
                hospital_data={"departments": department_data},
                academic_year=academic_year,
                generated_by_name=generated_by_name or "System"
            )
            
            # Get file size
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            # Update report record
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "xlsx"
            report.report_format = "EXCEL"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "hospital_wide",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": "Hospital-Wide report generated successfully"
            }
        except Exception as e:
            # Rollback any aborted transaction before updating report status
            try:
                self.db.rollback()
            except Exception:
                pass
            
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            
            raise


    # =====================================================
    # Rotation Report
    # =====================================================
    
    def get_rotation_report_data(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str,
        rotation_code: Optional[str] = None,
        block_number: Optional[int] = None,
        schedule_run_id: Optional[int] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get Rotation Report data in JSON format (for view mode).
        If rotation_code is None, returns data for all rotations.
        """
        self._set_schema_context(tenant_id)
        
        # Get schedule run
        if schedule_run_id:
            schedule_run = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.id == schedule_run_id,
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            ).first()
        else:
            base_query = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.academic_year == academic_year,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            )
            published_schedule = base_query.filter(
                ScheduleRun.published == True
            ).order_by(ScheduleRun.id.desc()).first()
            schedule_run = published_schedule if published_schedule else base_query.order_by(ScheduleRun.id.desc()).first()
        
        if not schedule_run:
            raise ValueError(f"No COMPLETED schedule found. Tenant: {tenant_id}, Dept: {department_id}, Year: {academic_year}")
        
        # Get rotation info if rotation_code provided
        rotations = self.utils.get_rotations(tenant_id, department_id)
        rotation = None
        if rotation_code:
            rotation = next((r for r in rotations if r.get("code", "").upper() == rotation_code.upper()), None)
            if not rotation:
                raise ValueError(f"Rotation with code '{rotation_code}' not found")
        
        # Load data
        residents = self.utils.get_residents(tenant_id, department_id, academic_year)
        blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
        if block_number:
            blocks = [b for b in blocks if b.get("block_number") == block_number]
        
        # Get assignments
        assignments_query = self.db.query(Assignment).join(
            Rotation, Assignment.rotation_id == Rotation.id
        ).filter(
            and_(
                Assignment.tenant_id == tenant_id,
                Assignment.department_id == department_id,
                Assignment.schedule_run_id == schedule_run.id
            )
        )
        # Filter by rotation_code if provided
        if rotation_code:
            assignments_query = assignments_query.filter(Rotation.code == rotation_code.upper())
        if block_number:
            block_ids = [b["id"] for b in blocks]
            assignments_query = assignments_query.filter(Assignment.block_id.in_(block_ids))
        assignments_query = assignments_query.all()
        
        # Create rotation lookup
        rotation_map = {r["id"]: r for r in rotations}
        
        assignments = [{"id": a.id, "resident_id": a.resident_id, "rotation_id": a.rotation_id, "block_id": a.block_id, "status": a.status} for a in assignments_query]
        
        # Build report data
        resident_map = {r["id"]: r for r in residents}
        block_map = {b["id"]: b for b in blocks}
        rotation_report_items = []
        for assignment in assignments:
            resident = resident_map.get(assignment["resident_id"])
            block = block_map.get(assignment["block_id"])
            rotation_info = rotation_map.get(assignment["rotation_id"])
            if resident and block:
                rotation_report_items.append({
                    "resident_id": assignment["resident_id"],
                    "resident_name": f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip(),
                    "pgy_level": resident.get("pgy_level"),
                    "cohort": resident.get("cohort"),
                    "track": resident.get("track"),
                    "block_id": assignment["block_id"],
                    "block_number": block.get("block_number"),
                    "block_start_date": block.get("start_date"),
                    "block_end_date": block.get("end_date"),
                    "rotation_code": rotation_info.get("code", "") if rotation_info else "",
                    "rotation_name": rotation_info.get("name", "") if rotation_info else "",
                    "assignment_id": assignment["id"],
                    "assignment_status": assignment["status"]
                })
        
        # Sort by rotation_code (if all rotations), then cohort, then PGY level, then block_number, then resident name
        def sort_key(x):
            rotation_code_val = x.get("rotation_code", "") if not rotation_code else ""
            cohort = x.get("cohort", "") or ""
            cohort_order = {"A": 1, "B": 2, "C": 3, "D": 4}
            cohort_priority = cohort_order.get(cohort.upper(), 99)
            pgy_level = x.get("pgy_level", 0) or 0
            block_number = x.get("block_number", 0) or 0
            resident_name = x.get("resident_name", "") or ""
            return (rotation_code_val, cohort_priority, pgy_level, block_number, resident_name)
        
        rotation_report_items.sort(key=sort_key)
        
        # Pagination
        total_records = len(rotation_report_items)
        page = page or 1
        page_size = page_size or 50
        offset = (page - 1) * page_size
        total_pages = (total_records + page_size - 1) // page_size if total_records > 0 else 0
        paginated_items = rotation_report_items[offset:offset + page_size]
        
        return {
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
            "data": {
                "academic_year": academic_year,
                "department_id": department_id,
                "rotation_code": rotation_code.upper() if rotation_code else None,
                "rotation_name": rotation.get("name", "") if rotation else None,
                "block_number": block_number,
                "schedule_run_id": schedule_run.id,
                "assignments": paginated_items,
                "blocks": blocks,
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z"
            }
        }
    
    def generate_rotation_report(
        self,
        tenant_id: int,
        department_id: int,
        user_id: Optional[int],
        academic_year: str,
        rotation_code: Optional[str] = None,
        block_number: Optional[int] = None,
        schedule_run_id: Optional[int] = None,
        generated_by_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate Rotation Report Excel file.
        If rotation_code is None, generates report for all rotations.
        """
        self._set_schema_context(tenant_id)
        
        department = self.db.query(Department).filter(
            and_(Department.id == department_id, Department.tenant_id == tenant_id)
        ).first()
        if not department:
            raise ValueError(f"Department with ID {department_id} not found in tenant {tenant_id}.")
        department_name = department.name
        
        # Get schedule run
        if schedule_run_id:
            schedule_run = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.id == schedule_run_id,
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            ).first()
        else:
            base_query = self.db.query(ScheduleRun).filter(
                and_(
                    ScheduleRun.tenant_id == tenant_id,
                    ScheduleRun.department_id == department_id,
                    ScheduleRun.academic_year == academic_year,
                    ScheduleRun.status.in_(["PUBLISHED", "COMPLETED"])
                )
            )
            published_schedule = base_query.filter(ScheduleRun.published == True).order_by(ScheduleRun.id.desc()).first()
            schedule_run = published_schedule if published_schedule else base_query.order_by(ScheduleRun.id.desc()).first()
        
        if not schedule_run:
            raise ValueError(f"No COMPLETED schedule found. Tenant: {tenant_id}, Dept: {department_id}, Year: {academic_year}")
        
        # Get rotation info if rotation_code provided
        rotations = self.utils.get_rotations(tenant_id, department_id)
        rotation = None
        if rotation_code:
            rotation = next((r for r in rotations if r.get("code", "").upper() == rotation_code.upper()), None)
            if not rotation:
                raise ValueError(f"Rotation with code '{rotation_code}' not found")
        
        # Create report record
        if rotation_code:
            report_name = f"Rotation Report - {rotation_code.upper()}"
        else:
            report_name = "Rotation Report - All Rotations"
        if block_number:
            report_name += f" (Block {block_number})"
        report = Report(
            tenant_id=tenant_id,
            department_id=department_id,
            report_type="rotation",
            report_name=report_name,
            status="GENERATING",
            generated_by=user_id,
            generated_at=datetime.utcnow(),
            parameters={"academic_year": academic_year, "rotation_code": rotation_code.upper() if rotation_code else None, "block_number": block_number, "schedule_run_id": schedule_run.id}
        )
        self.db.add(report)
        self.db.flush()
        report_id = report.id
        
        try:
            residents = self.utils.get_residents(tenant_id, department_id, academic_year)
            blocks = self.utils.get_blocks(tenant_id, department_id, academic_year)
            if block_number:
                blocks = [b for b in blocks if b.get("block_number") == block_number]
            
            # Get assignments for this specific schedule run
            assignments_query = self.db.query(Assignment).join(
                Rotation, Assignment.rotation_id == Rotation.id
            ).filter(
                and_(
                    Assignment.tenant_id == tenant_id,
                    Assignment.department_id == department_id,
                    Assignment.schedule_run_id == schedule_run.id
                )
            )
            # Filter by rotation_code if provided
            if rotation_code:
                assignments_query = assignments_query.filter(Rotation.code == rotation_code.upper())
            if block_number:
                block_ids = [b["id"] for b in blocks]
                assignments_query = assignments_query.filter(Assignment.block_id.in_(block_ids))
            assignments_query = assignments_query.all()
            
            # Create rotation lookup
            rotation_map = {r["id"]: r for r in rotations}
            
            assignments = [{"id": a.id, "resident_id": a.resident_id, "rotation_id": a.rotation_id, "block_id": a.block_id, "status": a.status} for a in assignments_query]
            resident_map = {r["id"]: r for r in residents}
            block_map = {b["id"]: b for b in blocks}
            
            rotation_report_data = []
            for assignment in assignments:
                resident = resident_map.get(assignment["resident_id"])
                block = block_map.get(assignment["block_id"])
                rotation_info = rotation_map.get(assignment["rotation_id"])
                if resident and block:
                    rotation_report_data.append({
                        "resident_id": assignment["resident_id"],
                        "resident_name": f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip(),
                        "pgy_level": resident.get("pgy_level"),
                        "cohort": resident.get("cohort"),
                        "track": resident.get("track"),
                        "block_number": block.get("block_number"),
                        "block_start_date": block.get("start_date"),
                        "block_end_date": block.get("end_date"),
                        "rotation_code": rotation_info.get("code", "") if rotation_info else "",
                        "rotation_name": rotation_info.get("name", "") if rotation_info else "",
                        "assignment_status": assignment["status"]
                    })
            
            # Sort by rotation_code (if all rotations), then cohort, then PGY level, then block_number, then resident name
            def sort_key(x):
                rotation_code_val = x.get("rotation_code", "") if not rotation_code else ""
                cohort = x.get("cohort", "") or ""
                cohort_order = {"A": 1, "B": 2, "C": 3, "D": 4}
                cohort_priority = cohort_order.get(cohort.upper(), 99)
                pgy_level = x.get("pgy_level", 0) or 0
                block_number = x.get("block_number", 0) or 0
                resident_name = x.get("resident_name", "") or ""
                return (rotation_code_val, cohort_priority, pgy_level, block_number, resident_name)
            
            rotation_report_data.sort(key=sort_key)
            
            file_path = self.storage.get_report_path(tenant_id, department_id, report.id)
            if rotation_code:
                file_name = f"rotation_report_{rotation_code.upper()}_{academic_year.replace('-', '_')}"
            else:
                file_name = f"rotation_report_all_{academic_year.replace('-', '_')}"
            if block_number:
                file_name += f"_block_{block_number}"
            file_name += f"_{report.id}.xlsx"
            full_path = self.storage.save_file(file_path, file_name)
            
            self.excel_gen.generate_rotation_report(
                file_path=full_path,
                rotation_report_data=rotation_report_data,
                rotation_code=rotation_code.upper() if rotation_code else None,
                rotation_name=rotation.get("name", "") if rotation else "All Rotations",
                academic_year=academic_year,
                block_number=block_number,
                department_name=department_name,
                generated_by_name=generated_by_name or "System"
            )
            
            import os
            file_size_bytes = os.path.getsize(full_path)
            file_size_kb = file_size_bytes // 1024
            
            report.file_name = file_name
            report.file_path = full_path
            report.file_format = "xlsx"
            report.report_format = "EXCEL"
            report.file_size_bytes = file_size_bytes
            report.file_size_kb = file_size_kb
            report.status = "COMPLETED"
            report.generated_at = datetime.utcnow()
            self.db.commit()
            
            return {
                "report_id": report.id,
                "report_type": "rotation",
                "file_name": file_name,
                "file_path": full_path,
                "file_size_kb": file_size_kb,
                "status": "COMPLETED",
                "message": f"Rotation report for {rotation_code.upper() if rotation_code else 'All Rotations'} generated successfully"
            }
        except Exception as e:
            try:
                self.db.rollback()
            except Exception:
                pass
            try:
                report = self.db.query(Report).filter(Report.id == report_id).first()
                if report:
                    report.status = "FAILED"
                    report.error_message = str(e)[:500]
                    self.db.commit()
            except Exception as update_error:
                try:
                    self.db.rollback()
                except:
                    pass
                print(f"Warning: Failed to update report status to FAILED: {str(update_error)}")
            raise e
