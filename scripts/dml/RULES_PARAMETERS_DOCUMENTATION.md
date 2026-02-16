# Rules Parameters Documentation
## Complete List of All Rule Parameters with Names, Values, and Data Types

**Total Rules: 40 (34 Hard + 6 Soft)**

---

## HARD RULES (34)

### 1. BLOCK_6_2
**Description:** 6+2 model: 6 weeks inpatient + 2 weeks outpatient per 8-week cycle  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "BLOCK_STRUCTURE" | String |
| inpatient_weeks | 6 | Integer |
| outpatient_weeks | 2 | Integer |
| cycle_blocks | 4 | Integer |
| clinic_position | 4 | Integer |

---

### 2. ACAD_YEAR
**Description:** Academic year: July 1 - June 30, 26 blocks of 2 weeks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "BLOCK_STRUCTURE" | String |
| total_blocks | 26 | Integer |
| block_duration_days | 14 | Integer |
| last_block_days | 15 | Integer |

---

### 3. VAC_COUNT
**Description:** 2 vacation blocks per resident per academic year  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "VACATION" | String |
| vacation_count | 2 | Integer |
| vacation_codes | ["VAC", "VACATION"] | Array[String] |

---

### 4. VAC_DIST
**Description:** 1 vacation in first 13 blocks, 1 in last 13 blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "VACATION" | String |
| first_half_count | 1 | Integer |
| second_half_count | 1 | Integer |
| first_half_end | 13 | Integer |
| second_half_start | 14 | Integer |

---

### 5. VAC_CLINIC
**Description:** Vacation cannot be on clinic blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "VACATION" | String |
| forbidden_rotation_types | ["CLINIC"] | Array[String] |

---

### 6. VAC_CONSEC
**Description:** Vacation blocks cannot be consecutive  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "VACATION" | String |
| min_gap_blocks | 1 | Integer |

---

### 7. COHORT_CLI
**Description:** Entire cohort (PGY1+PGY2+PGY3) together on clinic blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "COHORT" | String |
| clinic_codes | ["CLINIC"] | Array[String] |
| all_pgy_together | true | Boolean |

---

### 8. PGY1C_FLD
**Description:** PGY-1 Categorical: 9-11 floor day blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["CATEGORICAL"] | Array[String] |
| min_blocks | 9 | Integer |
| max_blocks | 11 | Integer |
| affected_codes | ["GMF", "TELE", "TELE3", "GERI", "ICU"] | Array[String] |

---

### 9. PGY1C_FLN
**Description:** PGY-1 Categorical: 3-4 floor night blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["CATEGORICAL"] | Array[String] |
| min_blocks | 3 | Integer |
| max_blocks | 4 | Integer |
| affected_codes | ["GMFN", "TELEN"] | Array[String] |

---

### 10. PGY1C_ICU
**Description:** PGY-1 Categorical: ~2 ICU blocks (days only, no ICU nights)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| target_blocks | 2 | Integer |
| day_only | true | Boolean |
| affected_codes | ["ICU"] | Array[String] |
| forbidden_codes | ["ICUN"] | Array[String] |

---

### 11. PGY1_FORB
**Description:** PGY-1 forbidden: HOSP, CCU, ONC, ED, CCM, MEDRHEUM, OFFSITE  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_ELIGIBILITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| forbidden_codes | ["HOSP", "HOSPN", "CCU", "ONC", "ED", "CCM", "MEDRHEUM", "OFFSITE"] | Array[String] |

---

### 12. PGY1C_JEO
**Description:** PGY-1 Categorical: 2 Jeopardy blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["CATEGORICAL"] | Array[String] |
| target_blocks | 2 | Integer |
| affected_codes | ["JEOP"] | Array[String] |

---

### 13. PGY1P_TEL
**Description:** PGY-1 Prelim: 4 Tele blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["PRELIM"] | Array[String] |
| target_blocks | 4 | Integer |
| affected_codes | ["TELE"] | Array[String] |

---

### 14. PGY1P_GMF
**Description:** PGY-1 Prelim: 4 GMF blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["PRELIM"] | Array[String] |
| target_blocks | 4 | Integer |
| affected_codes | ["GMF"] | Array[String] |

---

### 15. PGY1P_NT3
**Description:** PGY-1 Prelim: No Tele3  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_ELIGIBILITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["PRELIM"] | Array[String] |
| forbidden_codes | ["TELE3"] | Array[String] |

---

### 16. PGY1P_JEO
**Description:** PGY-1 Prelim: 4-5 Jeopardy blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["PRELIM"] | Array[String] |
| min_blocks | 4 | Integer |
| max_blocks | 5 | Integer |
| affected_codes | ["JEOP"] | Array[String] |

---

### 17. PGY2_FLD
**Description:** PGY-2: 7 floor day blocks (Tele, GMF, ICU)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [2] | Array[Integer] |
| target_blocks | 7 | Integer |
| affected_codes | ["TELE", "GMF", "ICU"] | Array[String] |

---

### 18. PGY2_FLN
**Description:** PGY-2: 3 floor night blocks (TeleN, Tele3N, ICUN - 1 each)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [2] | Array[Integer] |
| target_blocks | 3 | Integer |
| affected_codes | ["TELEN", "TELE3N", "ICUN"] | Array[String] |
| one_each | true | Boolean |

---

### 19. PGY2_ICU
**Description:** PGY-2: 2-3 ICU day blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [2] | Array[Integer] |
| min_blocks | 2 | Integer |
| max_blocks | 3 | Integer |
| affected_codes | ["ICU"] | Array[String] |

---

### 20. PGY2_CCU
**Description:** PGY-2: CCU mandatory at Block 1  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [2] | Array[Integer] |
| rotation_code | "CCU" | String |
| mandatory_block | 1 | Integer |

---

### 21. PGY2_ONC
**Description:** PGY-2: Oncology mandatory at Block 4  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [2] | Array[Integer] |
| rotation_code | "ONC" | String |
| mandatory_block | 4 | Integer |

---

### 22. PGY2_OFF
**Description:** PGY-2: 1 Offsite elective mandatory  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [2] | Array[Integer] |
| rotation_code | "OFFSITE" | String |
| target_blocks | 1 | Integer |

---

### 23. PGY2_CCM
**Description:** PGY-2: 1 CCM elective mandatory  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [2] | Array[Integer] |
| rotation_code | "CCM" | String |
| target_blocks | 1 | Integer |

---

### 24. PGY2_JEO
**Description:** PGY-2: 2 Jeopardy blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [2] | Array[Integer] |
| target_blocks | 2 | Integer |
| affected_codes | ["JEOP"] | Array[String] |

---

### 25. PGY3_FLD
**Description:** PGY-3: 3-4 floor day blocks (mostly HOSP + 1 Tele3)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [3] | Array[Integer] |
| min_blocks | 3 | Integer |
| max_blocks | 4 | Integer |
| affected_codes | ["HOSP", "TELE3"] | Array[String] |

---

### 26. PGY3_FLN
**Description:** PGY-3: 2-3 floor night blocks (1 TeleN, rest HOSPN)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [3] | Array[Integer] |
| min_blocks | 2 | Integer |
| max_blocks | 3 | Integer |
| affected_codes | ["TELEN", "HOSPN"] | Array[String] |
| telen_count | 1 | Integer |

---

### 27. PGY3_ICU
**Description:** PGY-3: 2-3 ICU blocks (ICUD + ICUN)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [3] | Array[Integer] |
| min_blocks | 2 | Integer |
| max_blocks | 3 | Integer |
| affected_codes | ["ICU", "ICUN"] | Array[String] |

---

### 28. PGY3_CCU
**Description:** PGY-3: CCU mandatory at Block 1  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [3] | Array[Integer] |
| rotation_code | "CCU" | String |
| mandatory_block | 1 | Integer |

---

### 29. PGY3_MRH
**Description:** PGY-3: 1 Med-Rheum block mandatory  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [3] | Array[Integer] |
| rotation_code | "MEDRHEUM" | String |
| target_blocks | 1 | Integer |

---

### 30. PGY3_ED
**Description:** PGY-3: 2 ED blocks (2 PGY3 together per block)  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [3] | Array[Integer] |
| rotation_code | "ED" | String |
| target_blocks | 2 | Integer |
| requires_pairing | true | Boolean |
| pairing_count | 2 | Integer |

---

### 31. PGY3_JEO
**Description:** PGY-3: 2 Jeopardy blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [3] | Array[Integer] |
| target_blocks | 2 | Integer |
| affected_codes | ["JEOP"] | Array[String] |

---

### 32. CHIEF_ELE
**Description:** Chiefs: Only 3 elective blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [3] | Array[Integer] |
| applicable_role | ["CHIEF"] | Array[String] |
| target_blocks | 3 | Integer |
| rotation_type | "ELECTIVE" | String |

---

### 33. CHIEF_TTC
**Description:** Chiefs: 2 TTC (Transition to Chief) blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "MANDATORY" | String |
| applicable_pgy | [3] | Array[Integer] |
| applicable_role | ["CHIEF"] | Array[String] |
| rotation_code | "TTC" | String |
| target_blocks | 2 | Integer |

---

### 34. NO_CONSEC
**Description:** No consecutive ICU or Night blocks  
**Type:** Hard | **Severity:** Critical

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "CONSECUTIVE" | String |
| max_consecutive | 1 | Integer |
| affected_codes | ["ICU", "ICUN", "HOSPN", "TELEN", "GMFN", "TELE3N"] | Array[String] |

---

## SOFT RULES (6)

### 35. PREF_SAT
**Description:** Maximize resident preference satisfaction  
**Type:** Soft | **Severity:** Major

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PREFERENCE" | String |
| preference_weight | 1.0 | Float |
| penalty_weight | 100 | Integer |

---

### 36. FAIRNESS
**Description:** Fair distribution of critical rotations  
**Type:** Soft | **Severity:** Major

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "FAIRNESS" | String |
| fairness_weight | 0.7 | Float |
| critical_codes | ["ICU", "ICUN", "HOSPN", "JEOP"] | Array[String] |

---

### 37. PGY1C_ELE
**Description:** PGY-1 Categorical: 3-4 elective blocks  
**Type:** Soft | **Severity:** Major

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["CATEGORICAL"] | Array[String] |
| min_blocks | 3 | Integer |
| max_blocks | 4 | Integer |
| rotation_type | "ELECTIVE" | String |
| penalty_weight | 200 | Integer |

---

### 38. PGY1P_ELE
**Description:** PGY-1 Prelim: 9-10 elective blocks  
**Type:** Soft | **Severity:** Major

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [1] | Array[Integer] |
| applicable_track | ["PRELIM"] | Array[String] |
| min_blocks | 9 | Integer |
| max_blocks | 10 | Integer |
| rotation_type | "ELECTIVE" | String |
| penalty_weight | 200 | Integer |

---

### 39. PGY2_ELE
**Description:** PGY-2: ~5 elective blocks  
**Type:** Soft | **Severity:** Major

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [2] | Array[Integer] |
| target_blocks | 5 | Integer |
| rotation_type | "ELECTIVE" | String |
| penalty_weight | 200 | Integer |

---

### 40. PGY3_ELE
**Description:** PGY-3: 6-7 elective blocks  
**Type:** Soft | **Severity:** Major

| Parameter Name | Value | Data Type |
|---------------|------|-----------|
| category | "PGY_QUANTITY" | String |
| applicable_pgy | [3] | Array[Integer] |
| min_blocks | 6 | Integer |
| max_blocks | 7 | Integer |
| rotation_type | "ELECTIVE" | String |
| penalty_weight | 200 | Integer |

---

## PARAMETER SUMMARY BY DATA TYPE

### String Parameters
- `category`: Rule category identifier
- `rotation_code`: Specific rotation code (e.g., "CCU", "ONC", "ED")
- `rotation_type`: Type of rotation (e.g., "ELECTIVE", "CLINIC")

### Integer Parameters
- `inpatient_weeks`, `outpatient_weeks`, `cycle_blocks`, `clinic_position`
- `total_blocks`, `block_duration_days`, `last_block_days`
- `vacation_count`, `first_half_count`, `second_half_count`, `first_half_end`, `second_half_start`
- `min_gap_blocks`
- `min_blocks`, `max_blocks`, `target_blocks`
- `mandatory_block`
- `max_consecutive`
- `telen_count`, `pairing_count`
- `preference_weight`, `penalty_weight` (as Integer in some rules)

### Float Parameters
- `preference_weight`: 1.0
- `fairness_weight`: 0.7
- `penalty_weight`: 200 (stored as Integer in some rules, but conceptually a weight)

### Boolean Parameters
- `all_pgy_together`: true
- `day_only`: true
- `one_each`: true
- `requires_pairing`: true

### Array[Integer] Parameters
- `applicable_pgy`: [1], [2], [3], or combinations

### Array[String] Parameters
- `applicable_track`: ["CATEGORICAL"], ["PRELIM"]
- `applicable_role`: ["CHIEF"]
- `vacation_codes`: ["VAC", "VACATION"]
- `forbidden_rotation_types`: ["CLINIC"]
- `affected_codes`: Various rotation codes
- `forbidden_codes`: Various rotation codes
- `clinic_codes`: ["CLINIC"]
- `critical_codes`: ["ICU", "ICUN", "HOSPN", "JEOP"]

---

## NOTES

1. All parameters are stored as JSONB in the database
2. Arrays are JSON arrays (e.g., `[1, 2, 3]` or `["CATEGORICAL", "PRELIM"]`)
3. Numbers can be Integer or Float depending on context
4. Boolean values are JSON booleans (`true`/`false`)
5. String values are JSON strings (quoted)

