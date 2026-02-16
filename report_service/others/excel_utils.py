"""
Excel Generation Utility
Handles Excel (.xlsx) file generation for reports.
"""
from typing import List, Dict, Any, Optional
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
from sqlalchemy.orm import Session

# Fixed rotation codes for the 4 categories (FLOORS, NIGHTS, ICU). Other rotations are not under any category.
FLOOR_CODES = ["HOSP", "TELE", "TELE3", "GMF", "GERI"]
NIGHT_CODES = ["TELEN", "HOSPN", "GMFN", "TELE3N"]  # Nights(T)=TELEN, HOSPN, NIGHTS=GMFN, T3NIGHTS=TELE3N
ICU_CODES = ["ICU", "ICUN"]


def _build_master_grid_columns(rotations: List[Dict[str, Any]]) -> tuple:
    """
    Build the exact column layout for the Master Grid rotation count section:
    INPATIENT: FLOORS+ICU+NIGHTS (total), ELECTIVE(INCL JEOP)+OFFSITE, JEOP
    FLOORS: TOTAL FLOORS, HOSP, TELE, TELE3, GMF, GERI
    NIGHTS: TOTAL, Nights(T), HOSPN, NIGHTS, T3NIGHTS
    ICU: TOTAL ICU, ICU D, ICU N
    Then all other rotations (no category header).
    Returns (columns_list, category_ranges). Each column: {"category": str|None, "header": str, "type": "computed"|"rotation", "code": str|None, "codes": list|None}.
    """
    all_floor_icu_night = FLOOR_CODES + ICU_CODES + NIGHT_CODES
    elective_offsite_jeop_codes_set = set()
    if rotations:
        for r in rotations:
            code = (r.get("code") or "").upper().strip()
            if not code:
                continue
            cat = (r.get("rotation_category") or "").upper()
            if cat in ("ELECTIVE", "JEOPARDY") or code == "OFFSITE":
                elective_offsite_jeop_codes_set.add(code)
    elective_offsite_jeop_codes_set.add("JEOP")
    elective_offsite_jeop_codes = list(elective_offsite_jeop_codes_set)

    columns_list: List[Dict[str, Any]] = [
        # INPATIENT
        {"category": "INPATIENT", "header": "FLOORS + ICU + NIGHTS", "type": "computed", "code": None, "codes": all_floor_icu_night},
        {"category": "INPATIENT", "header": "ELECTIVE(INCL JEOP)+OFFSITE", "type": "computed", "code": None, "codes": elective_offsite_jeop_codes},
        {"category": "INPATIENT", "header": "JEOP", "type": "rotation", "code": "JEOP", "codes": None},
        # FLOORS
        {"category": "FLOORS", "header": "TOTAL FLOORS", "type": "computed", "code": None, "codes": FLOOR_CODES},
        {"category": "FLOORS", "header": "HOSP", "type": "rotation", "code": "HOSP", "codes": None},
        {"category": "FLOORS", "header": "TELE", "type": "rotation", "code": "TELE", "codes": None},
        {"category": "FLOORS", "header": "TELE3", "type": "rotation", "code": "TELE3", "codes": None},
        {"category": "FLOORS", "header": "GMF", "type": "rotation", "code": "GMF", "codes": None},
        {"category": "FLOORS", "header": "GERI", "type": "rotation", "code": "GERI", "codes": None},
        # NIGHTS
        {"category": "NIGHTS", "header": "TOTAL", "type": "computed", "code": None, "codes": NIGHT_CODES},
        {"category": "NIGHTS", "header": "Nights(T)", "type": "rotation", "code": "TELEN", "codes": None},
        {"category": "NIGHTS", "header": "HOSPN", "type": "rotation", "code": "HOSPN", "codes": None},
        {"category": "NIGHTS", "header": "NIGHTS", "type": "rotation", "code": "GMFN", "codes": None},
        {"category": "NIGHTS", "header": "T3NIGHTS", "type": "rotation", "code": "TELE3N", "codes": None},
        # ICU
        {"category": "ICU", "header": "TOTAL ICU", "type": "computed", "code": None, "codes": ICU_CODES},
        {"category": "ICU", "header": "ICU D", "type": "rotation", "code": "ICU", "codes": None},
        {"category": "ICU", "header": "ICU N", "type": "rotation", "code": "ICUN", "codes": None},
    ]
    # Only exclude codes that have their own column in the fixed section (so electives appear in "other" too)
    codes_with_own_column = set()
    for col in columns_list:
        if col["type"] == "rotation" and col["code"]:
            codes_with_own_column.add(col["code"].upper())
    # Other rotations: not under any category - includes all electives as individual count columns at the end
    other_rotations = []
    if rotations:
        sorted_rotations = sorted(
            rotations,
            key=lambda r: (r.get("display_order") is None, r.get("display_order") or 0, (r.get("code") or "").upper()),
        )
        for r in sorted_rotations:
            code = (r.get("code") or "").upper().strip()
            if code and code not in codes_with_own_column:
                other_rotations.append({"category": None, "header": code, "type": "rotation", "code": code, "codes": None})
    columns_list.extend(other_rotations)

    # Category ranges for merged row-1 headers (only INPATIENT, FLOORS, NIGHTS, ICU; no header for "other")
    category_ranges: List[tuple] = []
    start = 0
    for cat in ["INPATIENT", "FLOORS", "NIGHTS", "ICU"]:
        end = start
        while end < len(columns_list) and columns_list[end].get("category") == cat:
            end += 1
        if end > start:
            category_ranges.append((cat, start, end - 1))
        start = end

    return columns_list, category_ranges


class ExcelGenerator:
    """Excel file generator for reports"""
    
    def __init__(self):
        self.header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        self.header_font = Font(color="FFFFFF", bold=True, size=11)
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Color fills for rotation types (matching client's format)
        self.rotation_fill = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")  # Yellow
        self.night_elec_fill = PatternFill(start_color="ADD8E6", end_color="ADD8E6", fill_type="solid")  # Light blue
        self.clinic_fill = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")  # Light red
        self.cohort_header_fill = PatternFill(start_color="000000", end_color="000000", fill_type="solid")  # Black
        # Category-based rotation count header colors: only 4 categories + Other (no category)
        self.category_fills = {
            "INPATIENT": PatternFill(start_color="D8BFD8", end_color="D8BFD8", fill_type="solid"),   # Light purple
            "FLOORS": PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid"),       # Light yellow
            "NIGHTS": PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid"),      # Light yellow
            "ICU": PatternFill(start_color="87CEEB", end_color="87CEEB", fill_type="solid"),         # Sky blue
            "OTHER": PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid"),      # No category
        }
    
    def generate_master_grid(
        self,
        file_path: str,
        residents: List[Dict[str, Any]],
        blocks: List[Dict[str, Any]],
        assignments: Dict[tuple, str],
        academic_year: str,
        department_name: str = "",
        generated_by_name: str = "System",
        include_fairness: bool = False,
        include_violations: bool = False,
        db: Optional[Session] = None,
        tenant_id: Optional[int] = None,
        department_id: Optional[int] = None,
        cohort_sequences: Optional[Dict[str, Dict[int, str]]] = None,
        rotations: Optional[List[Dict[str, Any]]] = None,
    ):
        """
        Generate Master Grid Excel report with cohort-based layout.
        
        Format matches client's expected layout:
        - Grouped by cohort (A, B, C, D)
        - Block type header row (ROTATION, NIGHT/ELEC, CLINIC) with colors
        - Resident IDs like "A y1-1", "A y2-1"
        - Color coding: Green=ROTATION, Yellow=NIGHT/ELEC, Red=CLINIC
        - One column per rotation with count of blocks per resident (resident x rotation count matrix)
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Master Grid"
        
        sorted_blocks = sorted(blocks, key=lambda x: x.get("block_number", 0))
        num_blocks = len(sorted_blocks)
        
        # Build column layout: fixed INPATIENT/FLOORS/NIGHTS/ICU columns + other rotations (no category name for "other")
        columns_list: List[Dict[str, Any]] = []
        category_ranges: List[tuple] = []
        column_to_category: Dict[int, str] = {}
        if rotations:
            columns_list, category_ranges = _build_master_grid_columns(rotations)
            for i, col in enumerate(columns_list):
                cat = col.get("category")
                if cat:
                    column_to_category[i] = cat
        else:
            # Fallback: all rotation codes from assignments, no category grouping
            all_codes = sorted({(code or "").upper().strip() for (_, _), code in assignments.items() if (code or "").strip()})
            for code in all_codes:
                columns_list.append({"category": None, "header": code, "type": "rotation", "code": code, "codes": None})
        num_rotation_columns = len(columns_list)
        
        # Group residents by cohort
        residents_by_cohort = {"A": [], "B": [], "C": [], "D": []}
        for resident in residents:
            cohort = (resident.get("cohort") or "A").upper()
            if cohort in residents_by_cohort:
                residents_by_cohort[cohort].append(resident)
        
        # Sort residents within each cohort by PGY then by index
        for cohort in residents_by_cohort:
            residents_by_cohort[cohort] = sorted(
                residents_by_cohort[cohort],
                key=lambda r: (r.get("pgy_level", 1), r.get("id", 0))
            )
        
        row = 1
        
        # Row 1: Block numbers header
        ws.cell(row=row, column=1, value="").border = self.border
        ws.cell(row=row, column=2, value="").border = self.border
        ws.cell(row=row, column=3, value="").border = self.border
        ws.cell(row=row, column=4, value="").border = self.border  # Track column header
        col = 5  # Block columns start at column 5 now
        for block in sorted_blocks:
            block_num = block.get("block_number", 0)
            cell = ws.cell(row=row, column=col, value=f"BLOCK {block_num}")
            cell.font = Font(bold=True, size=10)
            cell.alignment = Alignment(horizontal='center')
            cell.border = self.border
            col += 1
        # Rotation count section: row 1 = category headers (merged for INPATIENT/FLOORS/NIGHTS/ICU only), row 2 = column headers
        first_rotation_col = col
        if category_ranges:
            # Row 1: merged cells per category (only the 4 categories; "other" columns have no merged header)
            for cat_name, start_idx, end_idx in category_ranges:
                c_start = first_rotation_col + start_idx
                c_end = first_rotation_col + end_idx
                cell = ws.cell(row=row, column=c_start, value=cat_name)
                cell.font = Font(bold=True, size=10)
                cell.alignment = Alignment(horizontal='center', vertical='center')
                cell.border = self.border
                cell.fill = self.category_fills.get(cat_name, self.category_fills["OTHER"])
                if c_start < c_end:
                    ws.merge_cells(start_row=row, start_column=c_start, end_row=row, end_column=c_end)
            row += 1
        else:
            # No rotations passed: single row of headers
            for col_def in columns_list:
                cell = ws.cell(row=row, column=col, value=col_def.get("header", ""))
                cell.font = Font(bold=True, size=9)
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                cell.border = self.border
                cell.fill = PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid")
                col += 1
            row += 1
        # Row 2: Block dates (if available)
        ws.cell(row=row, column=1, value="").border = self.border
        ws.cell(row=row, column=2, value="").border = self.border
        ws.cell(row=row, column=3, value="").border = self.border
        ws.cell(row=row, column=4, value="").border = self.border  # Track column
        col = 5  # Block columns start at column 5 now
        for block in sorted_blocks:
            start_date = block.get("start_date", "")
            end_date = block.get("end_date", "")
            if start_date and end_date:
                try:
                    start_str = datetime.fromisoformat(str(start_date).replace("Z", "")).strftime("%b %d")
                    end_str = datetime.fromisoformat(str(end_date).replace("Z", "")).strftime("%b %d")
                    date_str = f"{start_str} - {end_str}"
                except:
                    date_str = ""
            else:
                date_str = ""
            cell = ws.cell(row=row, column=col, value=date_str)
            cell.font = Font(size=8)
            cell.alignment = Alignment(horizontal='center')
            cell.border = self.border
            col += 1
        # Row 2 for rotation section: column headers (with category fill for the 4 categories; neutral for "other")
        for i, col_def in enumerate(columns_list):
            cell = ws.cell(row=row, column=col, value=col_def.get("header", ""))
            cell.font = Font(bold=True, size=9)
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            cell.border = self.border
            cat = column_to_category.get(i)
            cell.fill = self.category_fills.get(cat, self.category_fills["OTHER"]) if cat else self.category_fills["OTHER"]
            col += 1
        row += 1
        
        # Process each cohort
        for cohort in ["A", "B", "C", "D"]:
            cohort_residents = residents_by_cohort.get(cohort, [])
            if not cohort_residents:
                continue
            
            # Cohort header row with black background
            ws.cell(row=row, column=1, value=cohort)
            ws.cell(row=row, column=1).fill = self.cohort_header_fill
            ws.cell(row=row, column=1).font = Font(color="FFFFFF", bold=True, size=14)
            ws.cell(row=row, column=1).border = self.border
            ws.cell(row=row, column=2, value="").fill = self.cohort_header_fill
            ws.cell(row=row, column=2).border = self.border
            ws.cell(row=row, column=3, value="").fill = self.cohort_header_fill
            ws.cell(row=row, column=3).border = self.border
            ws.cell(row=row, column=4, value="").fill = self.cohort_header_fill
            ws.cell(row=row, column=4).border = self.border
            
            # Block type row for this cohort (ROTATION, NIGHT/ELEC, CLINIC)
            col = 5  # Block columns start at column 5 now
            for block in sorted_blocks:
                block_num = block.get("block_number", 0)
                
                # Get block type from cohort_sequences if provided
                block_type = "ROTATION"
                if cohort_sequences and cohort in cohort_sequences:
                    block_type = cohort_sequences[cohort].get(block_num, "ROTATION")
                
                cell = ws.cell(row=row, column=col, value=block_type)
                cell.font = Font(bold=True, size=9)
                cell.alignment = Alignment(horizontal='center')
                cell.border = self.border
                
                # Color based on block type
                if block_type == "CLINIC":
                    cell.fill = self.clinic_fill
                    cell.font = Font(bold=True, size=9, color="FFFFFF")
                elif block_type == "NIGHT/ELEC":
                    cell.fill = self.night_elec_fill
                else:  # ROTATION
                    cell.fill = self.rotation_fill
                
                col += 1
            # Empty cells for rotation count columns in block type row
            for _ in columns_list:
                cell = ws.cell(row=row, column=col, value="")
                cell.border = self.border
                cell.fill = PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid")
                col += 1
            row += 1
            
            # Track PGY counts for resident ID generation
            pgy_counts = {1: 0, 2: 0, 3: 0}
            
            # Resident rows
            for resident in cohort_residents:
                resident_id = resident.get("id")
                pgy = resident.get("pgy_level", 1)
                try:
                    pgy = int(pgy)
                except:
                    pgy = 1
                
                # Increment count for this PGY
                pgy_counts[pgy] = pgy_counts.get(pgy, 0) + 1
                resident_num = pgy_counts[pgy]
                
                # Generate resident ID like "A y1-1", "A y2-3"
                resident_label = f"{cohort} y{pgy}-{resident_num}"
                
                # Get resident name
                first_name = resident.get('first_name', '')
                last_name = resident.get('last_name', '')
                resident_name = f"{first_name} {last_name}".strip()
                
                # Get track and format for display
                track = resident.get('track', '')
                if track:
                    # Convert database format to display format
                    if track.upper() == 'CATEGORICAL':
                        track_display = 'Categorical'
                    elif track.upper() == 'PRELIM':
                        track_display = 'Preliminary'
                    else:
                        track_display = track
                else:
                    track_display = ''
                
                # Column A: Empty (cohort indicator column)
                ws.cell(row=row, column=1, value="").border = self.border
                
                # Column B: Resident ID
                cell = ws.cell(row=row, column=2, value=resident_label)
                cell.border = self.border
                cell.font = Font(size=10)
                
                # Column C: Resident Name
                cell = ws.cell(row=row, column=3, value=resident_name)
                cell.border = self.border
                cell.font = Font(size=9)
                
                # Column D: Track
                cell = ws.cell(row=row, column=4, value=track_display)
                cell.border = self.border
                cell.font = Font(size=9)
                cell.alignment = Alignment(horizontal='center')
                
                # Assignments for each block
                col = 5  # Block columns start at column 5 now
                rotation_counts: Dict[str, int] = {}
                for block in sorted_blocks:
                    block_id = block.get("id")
                    rotation_code = assignments.get((resident_id, block_id), "")
                    
                    # Write rotation code in grid
                    cell = ws.cell(row=row, column=col, value=rotation_code)
                    cell.border = self.border
                    cell.alignment = Alignment(horizontal='center')
                    cell.font = Font(size=9)
                    
                    # Light background based on block type
                    block_num = block.get("block_number", 0)
                    block_type = "ROTATION"
                    if cohort_sequences and cohort in cohort_sequences:
                        block_type = cohort_sequences[cohort].get(block_num, "ROTATION")
                    
                    if block_type == "CLINIC":
                        cell.fill = PatternFill(start_color="FFCCCC", end_color="FFCCCC", fill_type="solid")  # Light red
                    elif block_type == "NIGHT/ELEC":
                        cell.fill = PatternFill(start_color="D6EAF8", end_color="D6EAF8", fill_type="solid")  # Light blue
                    else:
                        cell.fill = PatternFill(start_color="FFFFCC", end_color="FFFFCC", fill_type="solid")  # Light yellow
                    
                    # Track rotation counts per resident for the academic year
                    if rotation_code:
                        key = (rotation_code or "").upper().strip()
                        if key:
                            rotation_counts[key] = rotation_counts.get(key, 0) + 1
                    
                    col += 1
                
                # One column per rotation/computed: write count or computed total per resident
                for i, col_def in enumerate(columns_list):
                    if col_def["type"] == "computed" and col_def.get("codes"):
                        count_val = sum(rotation_counts.get((c or "").upper(), 0) for c in col_def["codes"])
                    elif col_def["type"] == "rotation" and col_def.get("code"):
                        count_val = rotation_counts.get((col_def["code"] or "").upper(), 0)
                    else:
                        count_val = 0
                    cell = ws.cell(row=row, column=col, value=count_val)
                    cell.border = self.border
                    cell.font = Font(size=9)
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    cat = column_to_category.get(i)
                    cell.fill = self.category_fills.get(cat, self.category_fills["OTHER"]) if cat else self.category_fills["OTHER"]
                    col += 1
                
                row += 1
            
            # Empty row between cohorts
            row += 1
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 5   # Cohort indicator
        ws.column_dimensions['B'].width = 10  # Resident ID
        ws.column_dimensions['C'].width = 20  # Resident Name
        ws.column_dimensions['D'].width = 12  # Track
        for i in range(5, num_blocks + 5):  # Block columns start at column 5
            ws.column_dimensions[get_column_letter(i)].width = 14
        for i in range(first_rotation_col, first_rotation_col + num_rotation_columns):
            ws.column_dimensions[get_column_letter(i)].width = 10  # Rotation count columns
        
        # Add Legends sheet
        self._add_legend_sheet(wb, db=db, tenant_id=tenant_id, department_id=department_id)
        
        # Add Summary sheet (rotation need vs assigned by PGY II / PGY III)
        self._add_master_grid_summary_sheet(
            wb, residents=residents, assignments=assignments, blocks=blocks, rotations=rotations
        )
        
        wb.save(file_path)
    
    def _add_legend_sheet(
        self, 
        wb: Workbook, 
        db: Optional[Session] = None,
        tenant_id: Optional[int] = None,
        department_id: Optional[int] = None
    ):
        """
        Add legend sheet with rotation abbreviations.
        Fetches rotations from database if db session provided, otherwise uses fallback list.
        
        Args:
            wb: Workbook to add sheet to
            db: Optional database session
            tenant_id: Optional tenant ID for querying rotations
            department_id: Optional department ID for querying rotations
        """
        ws = wb.create_sheet("Legends")
        
        # Try to fetch rotations from database
        legend_data = [["Abbreviation", "Full Name"]]
        
        if db and tenant_id and department_id:
            try:
                from models.rotation import Rotation
                
                # Query active rotations for the tenant and department
                rotations = db.query(Rotation).filter(
                    Rotation.tenant_id == tenant_id,
                    Rotation.department_id == department_id,
                    Rotation.status == "Active"
                ).order_by(Rotation.code.asc()).all()
                
                # Build legend from database rotations
                for rotation in rotations:
                    legend_data.append([rotation.code, rotation.name])
                
            except Exception as e:
                # Fallback to hardcoded list if database query fails
                # This ensures the report can still be generated even if there's a DB issue
                legend_data.extend(self._get_fallback_legend())
        else:
            # Use fallback list if no database session provided
            legend_data.extend(self._get_fallback_legend())
        
        # Write legend data to sheet
        for row_idx, row_data in enumerate(legend_data, start=1):
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                if row_idx == 1:
                    cell.fill = self.header_fill
                    cell.font = self.header_font
                cell.border = self.border
        
        ws.column_dimensions['A'].width = 18
        ws.column_dimensions['B'].width = 40
    
    def _get_fallback_legend(self) -> List[List[str]]:
        """
        Get fallback legend data when database query is not available.
        Returns common rotation codes as a safety net.
        """
        return [
            # ICU Rotations
            ["ICU", "Intensive Care Unit"],
            ["ICUN", "Intensive Care Unit - Night"],
            # Night Float Rotations
            ["NF", "Night Float"],
            ["HOSPN", "Hospital Night Float"],
            ["TELEN", "Telemetry Night"],
            ["GMFN", "General Medicine Night Float"],
            ["NIGHT", "Night Float"],
            ["NIGHTFLOAT", "Night Float"],
            # Ward Rotations
            ["WARD", "Wards"],
            ["WARDS", "Wards"],
            ["GMW", "General Medicine Ward"],
            ["GMED", "General Medicine"],
            ["GM", "General Medicine"],
            ["INTW", "Intern Ward"],
            ["SENW", "Senior Ward"],
            # Clinic/Ambulatory Rotations
            ["CLINIC", "Clinic"],
            ["AMB", "Ambulatory Medicine"],
            ["OPD", "Outpatient Department"],
            # Emergency Department
            ["ED", "Emergency Department"],
            # Specialty Rotations
            ["CARD", "Cardiology"],
            ["NEPH", "Nephrology"],
            ["GI", "Gastroenterology"],
            ["HEMONC", "Hematology/Oncology"],
            ["ID", "Infectious Disease"],
            ["PULM", "Pulmonary Medicine"],
            ["CCM", "Critical Care Medicine"],
            ["ENDO", "Endocrinology"],
            ["RHEUM", "Rheumatology"],
            ["DERM", "Dermatology"],
            ["NEURO", "Neurology"],
            ["CONSULT", "Consult Service"],
            # Elective Rotations
            ["ELEC", "Elective"],
            ["ELECTIVE", "Elective"],
            # Vacation/Time Off
            ["VAC", "Vacation"],
            ["VACATION", "Vacation"],
            ["OFF", "Off"],
            # Coverage/Jeopardy
            ["JEOP", "Jeopardy"],
            ["JEOPARDY", "Jeopardy Coverage"],
            # Research
            ["RES", "Research"],
            ["RESEARCH", "Research"],
            # Administrative
            ["ADMIN", "Administrative"],
            ["ADMINISTRATIVE", "Administrative"]
        ]
    
    def _add_master_grid_summary_sheet(
        self,
        wb: Workbook,
        residents: List[Dict[str, Any]],
        assignments: Dict[tuple, str],
        blocks: List[Dict[str, Any]],
        rotations: Optional[List[Dict[str, Any]]] = None,
    ):
        """
        Add Summary sheet: resident-level grid by cohort (PGY2 and PGY3 only).
        COHORT A/B/C/D, each resident row with rotation counts, then NEEDS / TOTALS / DELTA.
        Cohort colors: A/C = light red/pink, B/D = light blue/green. VAC and VACATION both count as vacation.
        """
        ws = wb.create_sheet("Summary")
        num_blocks = len(blocks) if blocks else 0
        resident_by_id = {r["id"]: r for r in residents}
        
        # ---- Left grid: column order (header, code or None for computed)
        LEFT_GRID_COLS = [
            ("GMF", "GMF"),
            ("TELE", "TELE"),
            ("TELE3", "TELE3"),
            ("ICUD", "ICU"),
            ("ICUN", "ICUN"),
            ("HOSP", "HOSP"),
            ("CLINIC", "CLINIC"),
            ("NIGHTS", "GMFN"),
            ("T3NIGHTS", "TELE3N"),
            ("NIGHTS(T)", "TELEN"),
            ("HOSPN", "HOSPN"),
            ("MEDRHEUM", "MEDRHEUM"),
            ("CCM", "CCM"),
            ("ONC", "ONC"),
            ("CCU", "CCU"),
            ("ELECTIVES", None),  # computed
            ("JEOP", "JEOP"),
            ("OFFSITE", "OFFSITE"),
            ("VACATION", "VACATION"),  # VAC and VACATION both count as vacation
            ("ED", "ED"),
            ("TOTAL", None),  # computed
        ]
        # Normalize rotation code for counting: VAC -> VACATION so both are counted as vacation
        def _normalize_rotation_code(c: str) -> str:
            if not c:
                return c
            u = c.upper().strip()
            return "VACATION" if u == "VAC" else u
        elective_codes_set = set()
        if rotations:
            for r in rotations:
                code = (r.get("code") or "").upper().strip()
                cat = (r.get("rotation_category") or "").upper()
                if code and cat == "ELECTIVE":
                    elective_codes_set.add(code)
        elective_codes_set.add("OFFSITE")
        num_left_cols = 1 + len(LEFT_GRID_COLS)  # resident ID + rotation columns
        
        # Summary sheet is for PGY2 and PGY3 only
        residents_by_cohort = {"A": [], "B": [], "C": [], "D": []}
        for r in residents:
            pgy = int(r.get("pgy_level", 1))
            if pgy not in (2, 3):
                continue
            cohort = (r.get("cohort") or "A").upper()
            if cohort in residents_by_cohort:
                residents_by_cohort[cohort].append(r)
        for cohort in residents_by_cohort:
            residents_by_cohort[cohort] = sorted(
                residents_by_cohort[cohort],
                key=lambda x: (x.get("pgy_level", 1), x.get("id", 0)),
            )
        
        resident_rows: List[tuple] = []  # (resident_id_label, cohort, counts_dict)
        for cohort in ["A", "B", "C", "D"]:
            cohort_residents = residents_by_cohort.get(cohort, [])
            pgy_counts = {2: 0, 3: 0}
            for resident in cohort_residents:
                rid = resident.get("id")
                pgy = int(resident.get("pgy_level", 2))
                pgy_counts[pgy] = pgy_counts.get(pgy, 0) + 1
                label = f"{cohort} y{pgy}-{pgy_counts[pgy]}"
                counts: Dict[str, int] = {}
                for (_rid, block_id), code in assignments.items():
                    if _rid != rid or not (code or "").strip():
                        continue
                    c = _normalize_rotation_code(code)
                    counts[c] = counts.get(c, 0) + 1
                resident_rows.append((label, cohort, counts))
        
        # NEEDS: fixed target counts per rotation (client-specified)
        NEEDS_BY_CODE = {
            "GMF": 52, "TELE": 52, "ICUN": 52, "HOSP": 52, "CCU": 52,
            "TELE3": 26, "GMFN": 26, "TELE3N": 26, "TELEN": 26, "HOSPN": 26,
            "MEDRHEUM": 26, "CCM": 26, "ONC": 26,
            "ICU": 78, "JEOP": 78,
            "CLINIC": 300,
            "OFFSITE": 23, "ED": 46, "VACATION": 92,
        }
        NEEDS_ELECTIVES = 160
        totals_by_col: Dict[int, int] = {}
        needs_by_col: Dict[int, int] = {}
        for col_idx, (header, code) in enumerate(LEFT_GRID_COLS, start=2):
            if code:
                need = NEEDS_BY_CODE.get(code, 0)
                needs_by_col[col_idx] = need
                totals_by_col[col_idx] = sum(
                    rc.get(code, 0) for _, _, rc in resident_rows
                )
            else:
                if header == "ELECTIVES":
                    totals_by_col[col_idx] = sum(
                        sum(rc.get(c, 0) for c in elective_codes_set)
                        for _, _, rc in resident_rows
                    )
                    needs_by_col[col_idx] = NEEDS_ELECTIVES
                else:  # TOTAL
                    totals_by_col[col_idx] = sum(sum(rc.values()) for _, _, rc in resident_rows)
                    needs_by_col[col_idx] = 0
        
        # ---- Write LEFT side: header row
        left_header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        left_header_font = Font(color="FFFFFF", bold=True, size=10)
        ws.cell(row=1, column=1, value="").border = self.border
        ws.cell(row=1, column=1).fill = left_header_fill
        for col_idx, (header, _) in enumerate(LEFT_GRID_COLS, start=2):
            c = ws.cell(row=1, column=col_idx, value=header)
            c.border = self.border
            c.fill = left_header_fill
            c.font = left_header_font
            c.alignment = Alignment(horizontal="center", vertical="center")
        
        # Left grid: cohort header rows + resident rows; colors by cohort (A/C = light red/pink, B/D = light blue/green)
        row = 2
        cohort_fill_red = PatternFill(start_color="F4CCCC", end_color="F4CCCC", fill_type="solid")   # light red/pink for A, C
        cohort_fill_blue = PatternFill(start_color="D0E0F0", end_color="D0E0F0", fill_type="solid")  # light blue/green for B, D
        red_font = Font(size=10, color="FF0000")
        cohort_header_fill_black = PatternFill(start_color="000000", end_color="000000", fill_type="solid")
        cohort_header_font = Font(color="FFFFFF", bold=True, size=12)
        prev_cohort = None
        for label, cohort, counts in resident_rows:
            if prev_cohort is not None and cohort != prev_cohort:
                row += 1
            if cohort != prev_cohort:
                ws.cell(row=row, column=1, value=f"COHORT {cohort}").border = self.border
                ws.cell(row=row, column=1).fill = cohort_header_fill_black
                ws.cell(row=row, column=1).font = cohort_header_font
                for col_idx in range(2, num_left_cols + 1):
                    ws.cell(row=row, column=col_idx, value="").border = self.border
                    ws.cell(row=row, column=col_idx).fill = cohort_header_fill_black
                row += 1
            prev_cohort = cohort
            fill = cohort_fill_red if cohort in ("A", "C") else cohort_fill_blue
            ws.cell(row=row, column=1, value=label).border = self.border
            ws.cell(row=row, column=1).fill = fill
            ws.cell(row=row, column=1).font = Font(size=10)
            for col_idx, (header, code) in enumerate(LEFT_GRID_COLS, start=2):
                if code:
                    val = counts.get(code, 0)
                else:
                    if header == "ELECTIVES":
                        val = sum(counts.get(c, 0) for c in elective_codes_set)
                    else:
                        val = sum(counts.values())
                if header == "TOTAL":
                    val = sum(counts.values())
                cell = ws.cell(row=row, column=col_idx, value=val)
                cell.border = self.border
                cell.fill = fill
                cell.font = red_font if val and val >= 3 else Font(size=10)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            row += 1
        
        # TOTALS (above NEEDS), NEEDS, DELTA rows (left grid) - black background, white bold text
        totals_row = row
        needs_row = row + 1
        delta_row = row + 2
        bottom_row_fill = PatternFill(start_color="000000", end_color="000000", fill_type="solid")
        bottom_row_font = Font(bold=True, size=10, color="FFFFFF")
        for r, label in ((totals_row, "TOTALS"), (needs_row, "NEEDS"), (delta_row, "DELTA")):
            ws.cell(row=r, column=1, value=label).border = self.border
            ws.cell(row=r, column=1).fill = bottom_row_fill
            ws.cell(row=r, column=1).font = bottom_row_font
        for col_idx, (header, code) in enumerate(LEFT_GRID_COLS, start=2):
            need = needs_by_col.get(col_idx, 0)
            tot = totals_by_col.get(col_idx, 0)
            delta = tot - need if need else 0
            for r, val in ((totals_row, tot), (needs_row, need), (delta_row, delta)):
                cell = ws.cell(row=r, column=col_idx, value=val)
                cell.border = self.border
                cell.fill = bottom_row_fill
                cell.font = bottom_row_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
        
        # Column widths (left grid only)
        ws.column_dimensions["A"].width = 14
        for i in range(2, num_left_cols + 1):
            ws.column_dimensions[get_column_letter(i)].width = 10
    
    def _add_fairness_sheet(self, wb: Workbook, residents: List[Dict[str, Any]]):
        """Add fairness summary sheet"""
        ws = wb.create_sheet("Fairness Summary")
        
        headers = ["Resident ID", "Name", "PGY", "Average Fairness Score"]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = self.header_fill
            cell.font = self.header_font
            cell.border = self.border
        
        row = 2
        for resident in residents:
            resident_id = resident.get("id")
            name = f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip()
            pgy = str(resident.get("pgy_level", ""))
            fairness = resident.get("fairness_score")
            
            ws.cell(row=row, column=1, value=resident_id).border = self.border
            ws.cell(row=row, column=2, value=name).border = self.border
            ws.cell(row=row, column=3, value=pgy).border = self.border
            ws.cell(row=row, column=4, value=fairness if fairness is not None else "N/A").border = self.border
            row += 1
        
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 8
        ws.column_dimensions['D'].width = 20
    
    def _add_violations_sheet(self, wb: Workbook, residents: List[Dict[str, Any]]):
        """Add violations summary sheet"""
        ws = wb.create_sheet("Violations Summary")
        
        headers = ["Resident ID", "Name", "PGY", "Total Violations"]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = self.header_fill
            cell.font = self.header_font
            cell.border = self.border
        
        row = 2
        for resident in residents:
            resident_id = resident.get("id")
            name = f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip()
            pgy = str(resident.get("pgy_level", ""))
            violations = resident.get("violations_count", 0)
            
            ws.cell(row=row, column=1, value=resident_id).border = self.border
            ws.cell(row=row, column=2, value=name).border = self.border
            ws.cell(row=row, column=3, value=pgy).border = self.border
            ws.cell(row=row, column=4, value=violations).border = self.border
            row += 1
        
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 8
        ws.column_dimensions['D'].width = 18
    
    def generate_rotation_coverage(
        self,
        file_path: str,
        coverage_data: Dict[str, Any],
        academic_year: str,
        department_name: str = "",
        generated_by_name: str = "System"
    ):
        """
        Generate Rotation Coverage Excel report.
        
        Args:
            file_path: Output file path
            coverage_data: Dictionary with rotation coverage data
            academic_year: Academic year
            department_name: Department name
            generated_by_name: Name of person who generated the report
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Rotation Coverage"
        
        # Header row
        row = 1
        ws.merge_cells(f'A{row}:F{row}')
        header_cell = ws.cell(row=row, column=1)
        header_cell.value = f"Rotation Coverage Report - {academic_year}"
        header_cell.font = Font(bold=True, size=14)
        header_cell.alignment = Alignment(horizontal='center')
        row += 1
        
        # Metadata
        ws.merge_cells(f'A{row}:F{row}')
        meta_cell = ws.cell(row=row, column=1)
        meta_cell.value = f"Department: {department_name} | Generated By: {generated_by_name} | Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        meta_cell.font = Font(size=9, italic=True)
        row += 2
        
        # Process each rotation
        rotations = coverage_data.get("rotations", [])
        for rotation in rotations:
            rotation_code = rotation.get("rotation_code", "")
            rotation_name = rotation.get("rotation_name", "")
            total_assignments = rotation.get("total_assignments", 0)
            blocks_covered = rotation.get("blocks_covered", 0)
            block_coverage = rotation.get("block_coverage", [])
            
            # Rotation header
            ws.merge_cells(f'A{row}:F{row}')
            rotation_header = ws.cell(row=row, column=1)
            rotation_header.value = f"{rotation_code} - {rotation_name} (Total: {total_assignments} assignments, {blocks_covered} blocks)"
            rotation_header.font = Font(bold=True, size=12, color="366092")
            row += 1
            
            # Block coverage headers
            headers = ["Block Number", "Assigned Count", "Min Capacity", "Max Capacity", "Available Slots", "Status"]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col_idx, value=header)
                cell.fill = self.header_fill
                cell.font = self.header_font
                cell.border = self.border
            row += 1
            
            # Block coverage data
            for block_cov in block_coverage:
                block_num = block_cov.get("block_number", 0)
                assigned = block_cov.get("assigned_count", 0)
                min_cap = block_cov.get("min_capacity")
                max_cap = block_cov.get("max_capacity")
                available = block_cov.get("available_slots")
                is_under = block_cov.get("is_under_capacity", False)
                is_over = block_cov.get("is_over_capacity", False)
                
                status = "OK"
                if is_under:
                    status = "Under Capacity"
                elif is_over:
                    status = "Over Capacity"
                
                ws.cell(row=row, column=1, value=block_num).border = self.border
                ws.cell(row=row, column=2, value=assigned).border = self.border
                ws.cell(row=row, column=3, value=min_cap if min_cap is not None else "N/A").border = self.border
                ws.cell(row=row, column=4, value=max_cap if max_cap is not None else "N/A").border = self.border
                ws.cell(row=row, column=5, value=available if available is not None else "N/A").border = self.border
                ws.cell(row=row, column=6, value=status).border = self.border
                row += 1
            
            row += 1  # Space between rotations
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 15
        ws.column_dimensions['F'].width = 15
        
        wb.save(file_path)
    
    def generate_schedule_report(
        self,
        file_path: str,
        schedule_data: Dict[str, Any],
        department_name: str = "",
        generated_by_name: str = "System"
    ):
        """
        Generate Schedule Excel report.
        
        Args:
            file_path: Output file path
            schedule_data: Dictionary with schedule data
            department_name: Department name
            generated_by_name: Name of person who generated the report
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Schedule"
        
        academic_year = schedule_data.get("academic_year", "")
        schedule_id = schedule_data.get("schedule_id", "")
        
        # Header row
        row = 1
        max_cols = len(schedule_data.get("blocks", [])) + 4
        ws.merge_cells(f'A{row}:{get_column_letter(max_cols)}{row}')
        header_cell = ws.cell(row=row, column=1)
        header_cell.value = f"Schedule Report - {academic_year} (Schedule ID: {schedule_id})"
        header_cell.font = Font(bold=True, size=14)
        header_cell.alignment = Alignment(horizontal='center')
        row += 1
        
        # Metadata
        ws.merge_cells(f'A{row}:{get_column_letter(max_cols)}{row}')
        meta_cell = ws.cell(row=row, column=1)
        meta_cell.value = f"Department: {department_name} | Generated By: {generated_by_name} | Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        meta_cell.font = Font(size=9, italic=True)
        row += 2
        
        # Process cohorts
        cohorts = schedule_data.get("cohorts", [])
        blocks = schedule_data.get("blocks", [])
        
        for cohort_data in cohorts:
            cohort = cohort_data.get("cohort", "")
            residents = cohort_data.get("residents", [])
            
            # Cohort header
            ws.merge_cells(f'A{row}:{get_column_letter(max_cols)}{row}')
            cohort_header = ws.cell(row=row, column=1)
            cohort_header.value = f"Cohort {cohort}"
            cohort_header.font = Font(bold=True, size=12, color="366092")
            row += 1
            
            # Column headers
            col = 1
            ws.cell(row=row, column=col, value="Name").fill = self.header_fill
            ws.cell(row=row, column=col).font = self.header_font
            ws.cell(row=row, column=col).border = self.border
            col += 1
            
            ws.cell(row=row, column=col, value="PGY").fill = self.header_fill
            ws.cell(row=row, column=col).font = self.header_font
            ws.cell(row=row, column=col).border = self.border
            col += 1
            
            ws.cell(row=row, column=col, value="Cohort").fill = self.header_fill
            ws.cell(row=row, column=col).font = self.header_font
            ws.cell(row=row, column=col).border = self.border
            col += 1
            
            # Block headers
            for block in sorted(blocks, key=lambda x: x.get("block_number", 0)):
                block_num = block.get("block_number", 0)
                ws.cell(row=row, column=col, value=f"Block {block_num}").fill = self.header_fill
                ws.cell(row=row, column=col).font = self.header_font
                ws.cell(row=row, column=col).border = self.border
                ws.cell(row=row, column=col).alignment = Alignment(horizontal='center')
                col += 1
            
            row += 1
            
            # Resident rows
            for resident in residents:
                col = 1
                # Handle both formats: direct "name" or "first_name"/"last_name"
                if resident.get("name"):
                    name = resident.get("name", "")
                else:
                    name = f"{resident.get('first_name', '')} {resident.get('last_name', '')}".strip()
                # Handle both formats: "pgy" or "pgy_level"
                pgy = str(resident.get("pgy") or resident.get("pgy_level", ""))
                cohort_val = cohort  # Use the parent cohort from cohort_data
                assignments = resident.get("assignments", {})
                
                ws.cell(row=row, column=col, value=name).border = self.border
                col += 1
                ws.cell(row=row, column=col, value=pgy).border = self.border
                col += 1
                ws.cell(row=row, column=col, value=cohort_val).border = self.border
                col += 1
                
                # Assignments
                for block in sorted(blocks, key=lambda x: x.get("block_number", 0)):
                    block_num = block.get("block_number", 0)
                    assignment = assignments.get(f"block_{block_num}")
                    if assignment:
                        # Handle both string and dict formats
                        if isinstance(assignment, dict):
                            rotation_code = assignment.get("rotation_code", "")
                        else:
                            rotation_code = str(assignment)
                        ws.cell(row=row, column=col, value=rotation_code).border = self.border
                    else:
                        ws.cell(row=row, column=col, value="").border = self.border
                    ws.cell(row=row, column=col).alignment = Alignment(horizontal='center')
                    col += 1
                
                row += 1
            
            row += 1  # Space between cohorts
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 22
        ws.column_dimensions['B'].width = 8
        ws.column_dimensions['C'].width = 10
        for i in range(4, max_cols + 1):
            ws.column_dimensions[get_column_letter(i)].width = 15
        
        wb.save(file_path)
    
    def generate_custom_report(
        self,
        file_path: str,
        custom_data: List[Dict[str, Any]],
        report_config: Dict[str, Any],
        academic_year: str,
        department_name: str = "",
        generated_by_name: str = "System"
    ):
        """
        Generate Custom Analytics Excel report.
        
        Args:
            file_path: Output file path
            custom_data: List of report data items
            report_config: Report configuration with report_type
            academic_year: Academic year
            department_name: Department name
            generated_by_name: Name of person who generated the report
        """
        wb = Workbook()
        ws = wb.active
        
        report_type = report_config.get("report_type", "compensation")
        time_period = report_config.get("time_period", "weekly")
        
        # Set sheet title based on report type
        title_map = {
            "overworked": "Overworked Residents",
            "underworked": "Underworked Residents",
            "compensation": "Workload Compensation",
            "understaffed": "Understaffed Rotations",
            "callouts": "Callouts Report"
        }
        ws.title = title_map.get(report_type, "Custom Report")[:31]  # Excel limit
        
        # Header row
        row = 1
        ws.merge_cells(f'A{row}:H{row}')
        header_cell = ws.cell(row=row, column=1)
        header_cell.value = f"{title_map.get(report_type, 'Custom Report')} - {academic_year}"
        header_cell.font = Font(bold=True, size=14)
        header_cell.alignment = Alignment(horizontal='center')
        row += 1
        
        # Metadata
        ws.merge_cells(f'A{row}:H{row}')
        meta_cell = ws.cell(row=row, column=1)
        meta_cell.value = f"Department: {department_name} | Period: {time_period.capitalize()} | Generated By: {generated_by_name} | Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        meta_cell.font = Font(size=9, italic=True)
        row += 2
        
        # If no data, still show headers based on report type
        if not custom_data:
            custom_data = []
        
        # Generate based on report type
        if report_type == "overworked":
            headers = ["Name", "PGY", "Cohort", "Total Blocks", "Night Blocks", "ICU Blocks", "Excess Blocks", "Overwork Reason"]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col_idx, value=header)
                cell.fill = self.header_fill
                cell.font = self.header_font
                cell.border = self.border
            row += 1
            
            for item in custom_data:
                ws.cell(row=row, column=1, value=item.get("name", "")).border = self.border
                ws.cell(row=row, column=2, value=item.get("pgy", "")).border = self.border
                ws.cell(row=row, column=3, value=item.get("cohort", "")).border = self.border
                ws.cell(row=row, column=4, value=item.get("total_blocks", 0)).border = self.border
                ws.cell(row=row, column=5, value=item.get("night_blocks", 0)).border = self.border
                ws.cell(row=row, column=6, value=item.get("icu_blocks", 0)).border = self.border
                ws.cell(row=row, column=7, value=item.get("excess_blocks", 0)).border = self.border
                ws.cell(row=row, column=8, value=item.get("overwork_reason", "")).border = self.border
                row += 1
        
        elif report_type == "underworked":
            headers = ["Name", "PGY", "Cohort", "Total Blocks", "Vacation Blocks", "Shortage Blocks", "Expected Blocks"]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col_idx, value=header)
                cell.fill = self.header_fill
                cell.font = self.header_font
                cell.border = self.border
            row += 1
            
            for item in custom_data:
                ws.cell(row=row, column=1, value=item.get("name", "")).border = self.border
                ws.cell(row=row, column=2, value=item.get("pgy", "")).border = self.border
                ws.cell(row=row, column=3, value=item.get("cohort", "")).border = self.border
                ws.cell(row=row, column=4, value=item.get("total_blocks", 0)).border = self.border
                ws.cell(row=row, column=5, value=item.get("vacation_blocks", 0)).border = self.border
                ws.cell(row=row, column=6, value=item.get("shortage_blocks", 0)).border = self.border
                ws.cell(row=row, column=7, value=item.get("expected_blocks", 0)).border = self.border
                row += 1
        
        elif report_type == "compensation":
            headers = ["Name", "PGY", "Cohort", "Total", "Nights", "ICU", "Clinic", "Vacation", "Electives", "Night vs Avg", "ICU vs Avg", "Status"]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col_idx, value=header)
                cell.fill = self.header_fill
                cell.font = self.header_font
                cell.border = self.border
            row += 1
            
            for item in custom_data:
                ws.cell(row=row, column=1, value=item.get("name", "")).border = self.border
                ws.cell(row=row, column=2, value=item.get("pgy", "")).border = self.border
                ws.cell(row=row, column=3, value=item.get("cohort", "")).border = self.border
                ws.cell(row=row, column=4, value=item.get("total_blocks", 0)).border = self.border
                ws.cell(row=row, column=5, value=item.get("night_blocks", 0)).border = self.border
                ws.cell(row=row, column=6, value=item.get("icu_blocks", 0)).border = self.border
                ws.cell(row=row, column=7, value=item.get("clinic_blocks", 0)).border = self.border
                ws.cell(row=row, column=8, value=item.get("vacation_blocks", 0)).border = self.border
                ws.cell(row=row, column=9, value=item.get("elective_blocks", 0)).border = self.border
                ws.cell(row=row, column=10, value=item.get("night_vs_avg", 0)).border = self.border
                ws.cell(row=row, column=11, value=item.get("icu_vs_avg", 0)).border = self.border
                
                status_cell = ws.cell(row=row, column=12, value=item.get("balance_status", ""))
                status_cell.border = self.border
                # Color code status
                status = item.get("balance_status", "")
                if status == "Overworked":
                    status_cell.fill = PatternFill(start_color="FFCCCB", end_color="FFCCCB", fill_type="solid")
                elif status == "Underworked":
                    status_cell.fill = PatternFill(start_color="FFFFCC", end_color="FFFFCC", fill_type="solid")
                else:
                    status_cell.fill = PatternFill(start_color="90EE90", end_color="90EE90", fill_type="solid")
                row += 1
        
        elif report_type == "understaffed":
            headers = ["Rotation Code", "Rotation Name", "Min Capacity", "Understaffed Blocks", "Total Shortage"]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col_idx, value=header)
                cell.fill = self.header_fill
                cell.font = self.header_font
                cell.border = self.border
            row += 1
            
            for item in custom_data:
                ws.cell(row=row, column=1, value=item.get("rotation_code", "")).border = self.border
                ws.cell(row=row, column=2, value=item.get("rotation_name", "")).border = self.border
                ws.cell(row=row, column=3, value=item.get("min_capacity", 0)).border = self.border
                ws.cell(row=row, column=4, value=item.get("understaffed_blocks", 0)).border = self.border
                ws.cell(row=row, column=5, value=item.get("total_shortage", 0)).border = self.border
                row += 1
                
                # Add block details
                blocks = item.get("blocks", [])
                if blocks:
                    row += 1
                    ws.cell(row=row, column=2, value="Block Details:").font = Font(italic=True)
                    row += 1
                    for block in blocks[:10]:  # Limit to 10 blocks per rotation
                        ws.cell(row=row, column=2, value=f"Block {block.get('block_number', '')}").border = self.border
                        ws.cell(row=row, column=3, value=f"Assigned: {block.get('assigned', 0)}").border = self.border
                        ws.cell(row=row, column=4, value=f"Needed: {block.get('needed', 0)}").border = self.border
                        ws.cell(row=row, column=5, value=f"Shortage: {block.get('shortage', 0)}").border = self.border
                        row += 1
                    row += 1
        
        elif report_type == "callouts":
            # Placeholder for callouts
            ws.cell(row=row, column=1, value="Callout tracking requires a separate callouts table.").font = Font(italic=True)
            row += 1
            ws.cell(row=row, column=1, value="Suggested fields: resident_id, date, reason, approved_status, shift_type")
        
        else:
            # Default: workload summary
            headers = ["Name", "PGY", "Cohort", "Total Blocks", "Night Blocks", "ICU Blocks", "Clinic Blocks", "Vacation Blocks", "Elective Blocks"]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws.cell(row=row, column=col_idx, value=header)
                cell.fill = self.header_fill
                cell.font = self.header_font
                cell.border = self.border
            row += 1
            
            for item in custom_data:
                ws.cell(row=row, column=1, value=item.get("name", "")).border = self.border
                ws.cell(row=row, column=2, value=item.get("pgy", "")).border = self.border
                ws.cell(row=row, column=3, value=item.get("cohort", "")).border = self.border
                ws.cell(row=row, column=4, value=item.get("total_blocks", 0)).border = self.border
                ws.cell(row=row, column=5, value=item.get("night_blocks", 0)).border = self.border
                ws.cell(row=row, column=6, value=item.get("icu_blocks", 0)).border = self.border
                ws.cell(row=row, column=7, value=item.get("clinic_blocks", 0)).border = self.border
                ws.cell(row=row, column=8, value=item.get("vacation_blocks", 0)).border = self.border
                ws.cell(row=row, column=9, value=item.get("elective_blocks", 0)).border = self.border
                row += 1
        
        # Adjust column widths based on report type
        if report_type == "overworked":
            ws.column_dimensions['A'].width = 25  # Name
            ws.column_dimensions['B'].width = 8   # PGY
            ws.column_dimensions['C'].width = 10  # Cohort
            ws.column_dimensions['D'].width = 14  # Total Blocks
            ws.column_dimensions['E'].width = 14  # Night Blocks
            ws.column_dimensions['F'].width = 12  # ICU Blocks
            ws.column_dimensions['G'].width = 14  # Excess Blocks
            ws.column_dimensions['H'].width = 45  # Overwork Reason
        elif report_type == "underworked":
            ws.column_dimensions['A'].width = 25  # Name
            ws.column_dimensions['B'].width = 8   # PGY
            ws.column_dimensions['C'].width = 10  # Cohort
            ws.column_dimensions['D'].width = 14  # Total Blocks
            ws.column_dimensions['E'].width = 16  # Vacation Blocks
            ws.column_dimensions['F'].width = 16  # Shortage Blocks
            ws.column_dimensions['G'].width = 16  # Expected Blocks
        elif report_type == "compensation":
            ws.column_dimensions['A'].width = 25  # Name
            ws.column_dimensions['B'].width = 8   # PGY
            ws.column_dimensions['C'].width = 10  # Cohort
            ws.column_dimensions['D'].width = 10  # Total
            ws.column_dimensions['E'].width = 10  # Nights
            ws.column_dimensions['F'].width = 10  # ICU
            ws.column_dimensions['G'].width = 10  # Clinic
            ws.column_dimensions['H'].width = 12  # Vacation
            ws.column_dimensions['I'].width = 12  # Electives
            ws.column_dimensions['J'].width = 14  # Night vs Avg
            ws.column_dimensions['K'].width = 12  # ICU vs Avg
            ws.column_dimensions['L'].width = 14  # Status
        elif report_type == "understaffed":
            ws.column_dimensions['A'].width = 15  # Rotation Code
            ws.column_dimensions['B'].width = 25  # Rotation Name
            ws.column_dimensions['C'].width = 14  # Min Capacity
            ws.column_dimensions['D'].width = 18  # Understaffed Blocks
            ws.column_dimensions['E'].width = 14  # Total Shortage
        else:
            ws.column_dimensions['A'].width = 25  # Name
            ws.column_dimensions['B'].width = 8   # PGY
            ws.column_dimensions['C'].width = 10  # Cohort
            ws.column_dimensions['D'].width = 14  # Total Blocks
            ws.column_dimensions['E'].width = 14  # Night Blocks
            ws.column_dimensions['F'].width = 12  # ICU Blocks
            ws.column_dimensions['G'].width = 14  # Clinic Blocks
            ws.column_dimensions['H'].width = 16  # Vacation Blocks
            ws.column_dimensions['I'].width = 16  # Elective Blocks
        
        wb.save(file_path)
    
    def generate_hospital_wide(
        self,
        file_path: str,
        hospital_data: Dict[str, Any],
        academic_year: str,
        generated_by_name: str = "System"
    ):
        """
        Generate Hospital-Wide Excel report.
        
        Args:
            file_path: Output file path
            hospital_data: Dictionary with hospital-wide data
            academic_year: Academic year
            generated_by_name: Name of person who generated the report
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Hospital-Wide"
        
        # Header row
        row = 1
        ws.merge_cells(f'A{row}:G{row}')
        header_cell = ws.cell(row=row, column=1)
        header_cell.value = f"Hospital-Wide Report - {academic_year}"
        header_cell.font = Font(bold=True, size=14)
        header_cell.alignment = Alignment(horizontal='center')
        row += 1
        
        # Metadata
        ws.merge_cells(f'A{row}:G{row}')
        meta_cell = ws.cell(row=row, column=1)
        meta_cell.value = f"Generated By: {generated_by_name} | Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        meta_cell.font = Font(size=9, italic=True)
        row += 2
        
        # Headers
        headers = ["Department ID", "Department Name", "Residents", "Rotations", "Schedules", "Violations", "Critical Violations", "Avg Fairness"]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=row, column=col_idx, value=header)
            cell.fill = self.header_fill
            cell.font = self.header_font
            cell.border = self.border
        row += 1
        
        # Department data
        departments = hospital_data.get("departments", [])
        for dept in departments:
            ws.cell(row=row, column=1, value=dept.get("department_id", "")).border = self.border
            ws.cell(row=row, column=2, value=dept.get("department_name", "")).border = self.border
            ws.cell(row=row, column=3, value=dept.get("total_residents", 0)).border = self.border
            ws.cell(row=row, column=4, value=dept.get("total_rotations", 0)).border = self.border
            ws.cell(row=row, column=5, value=dept.get("total_schedules", 0)).border = self.border
            ws.cell(row=row, column=6, value=dept.get("total_violations", 0)).border = self.border
            ws.cell(row=row, column=7, value=dept.get("total_critical_violations", 0)).border = self.border
            ws.cell(row=row, column=8, value=dept.get("average_fairness_score", "N/A")).border = self.border
            row += 1
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 25
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 12
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 18
        ws.column_dimensions['H'].width = 15
        
        wb.save(file_path)
    
    def generate_rotation_report(
        self,
        file_path: str,
        rotation_report_data: List[Dict[str, Any]],
        rotation_code: Optional[str] = None,
        rotation_name: str = "All Rotations",
        academic_year: str = "",
        block_number: Optional[int] = None,
        department_name: str = "",
        generated_by_name: str = "System"
    ):
        """
        Generate Rotation Report Excel file.
        
        Shows all residents assigned to rotations, optionally filtered by rotation code and block number.
        
        Args:
            file_path: Full path to save the Excel file
            rotation_report_data: List of assignment data dictionaries (includes rotation_code and rotation_name if all rotations)
            rotation_code: Rotation code (e.g., "GMF", "CLINIC") or None for all rotations
            rotation_name: Rotation name or "All Rotations"
            academic_year: Academic year
            block_number: Optional block number filter
            department_name: Department name
            generated_by_name: Name of person who generated the report
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Rotation Report"
        
        row = 1
        
        # Title
        if rotation_code:
            title_text = f"Rotation Report - {rotation_code}"
        else:
            title_text = "Rotation Report - All Rotations"
        ws.merge_cells(f'A{row}:G{row}' if not rotation_code else f'A{row}:F{row}')
        title_cell = ws.cell(row=row, column=1, value=title_text)
        title_cell.font = Font(bold=True, size=16)
        title_cell.alignment = Alignment(horizontal='center')
        row += 1
        
        # Subtitle
        subtitle_text = f"{rotation_name} | Academic Year: {academic_year}"
        if block_number:
            subtitle_text += f" | Block: {block_number}"
        ws.merge_cells(f'A{row}:G{row}' if not rotation_code else f'A{row}:F{row}')
        subtitle_cell = ws.cell(row=row, column=1, value=subtitle_text)
        subtitle_cell.font = Font(size=12)
        subtitle_cell.alignment = Alignment(horizontal='center')
        row += 1
        
        if department_name:
            ws.merge_cells(f'A{row}:G{row}' if not rotation_code else f'A{row}:F{row}')
            dept_cell = ws.cell(row=row, column=1, value=f"Department: {department_name}")
            dept_cell.font = Font(size=10)
            dept_cell.alignment = Alignment(horizontal='center')
            row += 1
        
        row += 1
        
        # Headers - include Rotation Code column if showing all rotations
        if rotation_code:
            headers = ["Block Number", "Resident Name", "PGY Level", "Cohort", "Track", "Block Dates", "Status"]
        else:
            headers = ["Rotation Code", "Rotation Name", "Block Number", "Resident Name", "PGY Level", "Cohort", "Track", "Block Dates", "Status"]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=row, column=col_idx, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = self.border
        row += 1
        
        # Data rows
        for item in rotation_report_data:
            block_num = item.get("block_number", "")
            resident_name = item.get("resident_name", "")
            pgy_level = item.get("pgy_level", "")
            cohort = item.get("cohort", "")
            track = item.get("track", "")
            block_start = item.get("block_start_date", "")
            block_end = item.get("block_end_date", "")
            status = item.get("assignment_status", "")
            rot_code = item.get("rotation_code", "")
            rot_name = item.get("rotation_name", "")
            
            # Format block dates
            date_str = ""
            if block_start and block_end:
                try:
                    start_str = datetime.fromisoformat(str(block_start).replace("Z", "")).strftime("%b %d, %Y")
                    end_str = datetime.fromisoformat(str(block_end).replace("Z", "")).strftime("%b %d, %Y")
                    date_str = f"{start_str} - {end_str}"
                except:
                    date_str = f"{block_start} - {block_end}"
            
            col = 1
            if not rotation_code:
                # Include rotation code and name columns when showing all rotations
                ws.cell(row=row, column=col, value=rot_code).border = self.border
                col += 1
                ws.cell(row=row, column=col, value=rot_name).border = self.border
                col += 1
            
            ws.cell(row=row, column=col, value=block_num).border = self.border
            col += 1
            ws.cell(row=row, column=col, value=resident_name).border = self.border
            col += 1
            ws.cell(row=row, column=col, value=pgy_level).border = self.border
            col += 1
            ws.cell(row=row, column=col, value=cohort).border = self.border
            col += 1
            ws.cell(row=row, column=col, value=track).border = self.border
            col += 1
            ws.cell(row=row, column=col, value=date_str).border = self.border
            col += 1
            ws.cell(row=row, column=col, value=status).border = self.border
            
            row += 1
        
        # Summary row
        row += 1
        merge_range = f'A{row}:G{row}' if not rotation_code else f'A{row}:F{row}'
        ws.merge_cells(merge_range)
        summary_cell = ws.cell(row=row, column=1, value=f"Total Assignments: {len(rotation_report_data)}")
        summary_cell.font = Font(bold=True, size=11)
        summary_cell.alignment = Alignment(horizontal='right')
        row += 1
        
        # Metadata
        ws.merge_cells(merge_range)
        meta_cell = ws.cell(row=row, column=1)
        meta_cell.value = f"Generated By: {generated_by_name} | Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        meta_cell.font = Font(size=9, italic=True)
        
        # Adjust column widths
        if rotation_code:
            ws.column_dimensions['A'].width = 15  # Block Number
            ws.column_dimensions['B'].width = 25  # Resident Name
            ws.column_dimensions['C'].width = 12  # PGY Level
            ws.column_dimensions['D'].width = 10  # Cohort
            ws.column_dimensions['E'].width = 15  # Track
            ws.column_dimensions['F'].width = 30  # Block Dates
            ws.column_dimensions['G'].width = 12  # Status
        else:
            ws.column_dimensions['A'].width = 12  # Rotation Code
            ws.column_dimensions['B'].width = 20  # Rotation Name
            ws.column_dimensions['C'].width = 15  # Block Number
            ws.column_dimensions['D'].width = 25  # Resident Name
            ws.column_dimensions['E'].width = 12  # PGY Level
            ws.column_dimensions['F'].width = 10  # Cohort
            ws.column_dimensions['G'].width = 15  # Track
            ws.column_dimensions['H'].width = 30  # Block Dates
            ws.column_dimensions['I'].width = 12  # Status
        
        wb.save(file_path)

