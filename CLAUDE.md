# Pipeline ILI Alignment Tool - Complete Project Context

**Last Updated:** 2026-02-08  
**Project:** Hackathon - Pipeline Inspection Data Alignment & Visualization  
**Timeline:** 12 hours  

---

## Table of Contents
1. [Project Overview](#project-overview)
2. [Business Problem](#business-problem)
3. [Solution Architecture](#solution-architecture)
4. [Data Structure](#data-structure)
5. [Tech Stack](#tech-stack)
6. [UI/UX Design](#uiux-design)
7. [Backend Architecture](#backend-architecture)
8. [Frontend Architecture](#frontend-architecture)
9. [API Specification](#api-specification)
10. [Implementation Details](#implementation-details)
11. [File Structure](#file-structure)
12. [Next Steps](#next-steps)

---

## Project Overview

### What We're Building
An automated web-based tool that aligns In-Line Inspection (ILI) pipeline datasets from different years, matches anomalies, calculates growth rates, and visualizes the results in an elegant, interactive interface.

### Key Features
- Upload Excel inspection reports from multiple years
- Set one dataset as "reference" (baseline)
- Automatically align other datasets to the reference (correcting odometer drift)
- Match anomalies across years
- Calculate severity scores with growth penalties
- Visualize 60,000 ft pipeline with anomalies
- Interactive detail panels showing cross-sections and metrics
- Downloadable aligned datasets and comparison reports

### Value Proposition
**Manual Process Today:** Integrity engineers spend weeks manually aligning datasets and matching anomalies  
**Our Solution:** Automated alignment + matching + visualization in minutes  
**Output:** Clean aligned Excel files + comparison reports for regulatory compliance

---

## Business Problem

### The Challenge
When pipelines are inspected multiple times (every 5-10 years), each ILI run produces an independent dataset. These datasets are NOT automatically aligned because:

1. **Odometer drift** - Distance measurement wheels slip/accumulate error
2. **Tool speed variations** - Different run conditions affect measurements
3. **Reference point changes** - Welds/valves may be added, removed, or re-identified
4. **Tool technology differences** - Different vendors characterize anomalies differently
5. **Anomaly evolution** - Defects grow, merge, or new ones form

### Current Manual Process
Engineers manually:
- Identify common reference points (girth welds, valves)
- Create "alignment zones" between fixed references
- Apply linear/non-linear adjustments to match segments
- Manually review anomaly pairs
- Takes weeks to months per pipeline segment
- Prone to human error and inconsistency

### Our Solution
Automated algorithm that:
- Matches girth welds between datasets
- Calculates position adjustments
- Corrects all anomaly positions
- Matches anomalies using distance, clock position, type, and dimensions
- Calculates growth rates
- Escalates severity scores for growing defects
- Generates downloadable reports

---

## Solution Architecture

### High-Level Flow

```
┌─────────────────┐
│  User uploads   │
│  Excel file     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐    First upload?
│  Set as         │───────Yes──────► Store as Reference
│  Reference or   │
│  Comparison?    │
└────────┬────────┘
         │
         No (Comparison file)
         │
         ▼
┌─────────────────┐
│  Backend        │
│  Processing:    │
│  1. Parse Excel │
│  2. Normalize   │
│  3. Align       │◄──── Uses Reference dataset
│  4. Match       │
│  5. Calculate   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Generate:      │
│  - Aligned.xlsx │
│  - Report.xlsx  │
│  - JSON for UI  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Frontend       │
│  Displays:      │
│  - Pipe viz     │
│  - Anomaly list │
│  - Details      │
└─────────────────┘
```

### Data States

**Per Year, We Have:**
1. **Raw Input** - Original uploaded Excel
   - Visual: Dotted line (unaligned)
   - Contains: Original odometer readings
   
2. **Reference** (only for baseline year)
   - Visual: Solid line
   - Status: This IS the baseline
   
3. **Aligned Output** (for comparison years)
   - Visual: Solid line
   - Contains: Corrected positions, matched anomalies, growth analysis

**Example with 3 years:**
- 2007: Raw (set as reference) → Solid blue line
- 2015: Raw → Dotted teal → Aligned → Solid teal
- 2022: Raw → Dotted purple → Aligned → Solid purple

### Core Algorithms

**1. Alignment Algorithm:**
```
- Extract girth welds from Reference dataset
- Extract girth welds from Comparison dataset
- Match welds using distance + joint length patterns
- Calculate position offset for each matched weld pair
- Interpolate corrections between matched welds
- Apply corrections to all anomaly positions in Comparison
```

**2. Anomaly Matching Algorithm:**
```
For each anomaly in Comparison dataset:
    Find candidates in Reference where:
        - Distance difference < 10 ft (after alignment)
        - Clock position difference < 30 minutes
        - Feature types compatible (metal loss = metal loss)
    
    If 1 candidate:
        Match with high confidence
    
    If multiple candidates:
        Score by: distance + clock + depth similarity
        Match to best score with medium confidence
    
    If 0 candidates:
        Mark as "NEW" anomaly
        
For each unmatched anomaly in Reference:
    Mark as "RESOLVED" (repaired or below detection limit)
```

**3. Severity Calculation:**
```python
def calculate_severity(anomaly, matched_previous=None):
    base_score = 0
    
    # Base severity from current metrics
    if anomaly.depth_percent >= 80: base_score += 5
    elif anomaly.depth_percent >= 60: base_score += 4
    elif anomaly.depth_percent >= 40: base_score += 3
    elif anomaly.depth_percent >= 20: base_score += 2
    else: base_score += 1
    
    # Growth penalty
    if matched_previous:
        growth = anomaly.depth_percent - matched_previous.depth_percent
        
        if growth > 20:    base_score += 4  # Major escalation
        elif growth > 10:  base_score += 3
        elif growth > 5:   base_score += 2
        elif growth > 0:   base_score += 1
    
    # New anomaly penalty
    if not matched_previous and anomaly.year > reference_year:
        base_score += 2
    
    return min(base_score, 10)  # Cap at 10

# Example:
# 2007: depth 15% → base = 2 → severity = 3/10
# 2015: depth 45%, grew 30% → base = 3 + 4 = 7 → severity = 9/10 ⚠️
```

---

## Data Structure

### Input Data (Excel Files)

**Available Datasets:**
- 2007: 2,446 rows, 15 columns, 711 defects
- 2015: 3,678 rows, 34 columns, 1,774 defects
- 2022: 5,233 rows, 43 columns, 2,644 defects

**Key Columns (vary by year/vendor):**
- Distance: `log dist. [ft]`, `Log Dist. [ft]`, `ILI Wheel Count [ft.]`
- Event: `event`, `Event Description`
- Depth: `depth [%]`, `Depth [%]`, `Metal Loss Depth [%]`
- Dimensions: `length [in]`, `width [in]`
- Clock: `o'clock`, `O'clock`, `O'clock [hh:mm]`
- Joint: `J. no.`, `Joint Number`

**Event Types:**
- **Defects:** metal loss, cluster, Dent, Metal Loss Manufacturing Anomaly
- **Reference Points:** Girth Weld, Bend, Valve, Tap, Tee
- **Infrastructure:** Above Ground Marker, Support, Attachment

### Output Data Structure

**Single JSON Response (all years combined):**

```json
{
  "project": {
    "id": "proj_abc123",
    "pipeline_length_ft": 60000
  },
  
  "reference": {
    "id": "ref_001",
    "filename": "pipeline_2007.xlsx",
    "year": 2007,
    "run_date": "2007-06-19",
    "pipe_color": "#60A5FA",
    "pipe_style": "solid",
    "anomaly_count": 711
  },
  
  "comparisons": [
    {
      "id": "comp_001",
      "filename": "pipeline_2015.xlsx",
      "year": 2015,
      "color": "#34D399",
      "raw": {
        "pipe_style": "dotted",
        "anomaly_count": 1774
      },
      "aligned": {
        "pipe_style": "solid",
        "anomaly_count": 1774,
        "alignment_quality": {
          "welds_matched": 1598,
          "avg_adjustment_ft": 12.3
        }
      },
      "comparison_stats": {
        "matched_anomalies": 487,
        "new_anomalies": 1287,
        "resolved_anomalies": 224,
        "growing_anomalies": 156
      }
    }
  ],
  
  "anomalies": [
    {
      // REFERENCE ANOMALY (2007)
      "id": "2007_ANO_001",
      "year": 2007,
      "distance_ft": 15234.5,
      "type": "metal_loss",
      "pipe_color": "#60A5FA",
      "severity_score": 3.0,
      "severity_level": "moderate",
      "marker_color": "#FB923C",
      "status": "growing",
      "matched_to": ["2015_ANO_567"],
      
      "metrics": {
        "depth_percent": 15.0,
        "depth_inches": 0.06,
        "length_inches": 6.0,
        "width_inches": 2.0,
        "clock_position": "02:00"
      },
      
      "location": {
        "joint_number": 428,
        "distance_to_upstream_weld_ft": 1.2,
        "elevation_ft": 245.3
      },
      
      "pressure_analysis": {
        "burst_pressure_psi": 1820,
        "safe_pressure_psi": 1200,
        "erf": 0.92,
        "rpr": 1.45
      }
    },
    {
      // MATCHED ANOMALY (2015) - SAME DEFECT, GROWN
      "id": "2015_ANO_567",
      "year": 2015,
      "distance_ft": 15235.8,  // Slightly different (aligned position)
      "type": "metal_loss",
      "pipe_color": "#34D399",
      "severity_score": 9.0,  // ESCALATED due to growth!
      "severity_level": "critical",
      "marker_color": "#DC2626",
      "status": "growing",
      "matched_to": ["2007_ANO_001"],
      
      "metrics": {
        "depth_percent": 45.2,  // GREW from 15% to 45.2%
        "depth_inches": 0.18,
        "length_inches": 12.5,  // DOUBLED in length
        "width_inches": 3.2,
        "clock_position": "02:15"
      },
      
      "comparison": {
        "growth_analysis": {
          "depth_change_percent": 30.2,
          "depth_change_inches": 0.12,
          "annual_growth_rate": 3.78,
          "years_between": 8,
          "risk_escalation": "high",
          "severity_change": {
            "from": 3.0,
            "to": 9.0,
            "reason": "Significant growth - depth +30%, length doubled"
          }
        },
        "previous_values": {
          "2007": {
            "depth_percent": 15.0,
            "length_inches": 6.0,
            "severity_score": 3.0
          }
        }
      },
      
      "recommendations": [
        "URGENT: Schedule excavation for visual inspection",
        "Growth rate exceeds acceptable threshold",
        "Consider repair within 6 months"
      ]
    },
    {
      // NEW ANOMALY (2015 only)
      "id": "2015_ANO_999",
      "year": 2015,
      "distance_ft": 20456.3,
      "type": "dent",
      "severity_score": 7.5,
      "severity_level": "high",
      "marker_color": "#EF4444",
      "status": "new",
      "matched_to": [],  // Not found in 2007
      "is_new": true,
      
      "metrics": {
        "dent_depth_percent": 6.5,
        "clock_position": "12:00"
      },
      
      "recommendations": [
        "New defect - investigate cause",
        "Check for external impact or ground movement"
      ]
    }
  ]
}
```

### Data Size

**Total Payload:**
- Uncompressed: ~11 MB (full Excel columns)
- With minimal fields: ~1.5 MB
- Gzipped: ~450 KB
- **Acceptable for one-time load**

**Rows:**
- Total anomalies: ~5,129 (across all years)
- Columns per anomaly: 17 essential fields

---

## Tech Stack

### Frontend
```
React 18 + Vite
├── TailwindCSS (styling)
├── Framer Motion (animations)
└── No other dependencies needed!
```

**Why:**
- ✅ Fast setup (30 seconds)
- ✅ Hot reload for rapid development
- ✅ TailwindCSS perfect for dark glassmorphism aesthetic
- ✅ Framer Motion for smooth slide-up panels

### Backend
```
Python FastAPI
├── Pandas (Excel processing)
├── NumPy (calculations)
├── OpenPyXL (Excel read/write)
└── Uvicorn (server)
```

**Why:**
- ✅ Python perfect for data processing
- ✅ Pandas built for Excel manipulation
- ✅ FastAPI faster than Flask, auto API docs
- ✅ Easy deployment

### Optional (If Time)
- **Database:** SQLite (for caching processed datasets)
- **Deployment:** Docker for easy packaging

---

## UI/UX Design

### Design Aesthetic

**Reference:** Dark glassmorphism dashboard (Extrados-style)
- Dark navy/purple gradient background (#0f0f23 → #1a1a35)
- Glass-morphic cards (backdrop-blur, white/5 opacity)
- Subtle borders (white/10)
- Rounded corners (2xl)
- Smooth animations

### Color Scheme

**Pipe Colors (by year):**
```css
2007 Reference: #60A5FA  /* Soft Blue */
2015 Comparison: #34D399  /* Soft Teal/Mint */
2022 Comparison: #A78BFA  /* Soft Purple */
```

**Defect Colors (by severity):**
```css
Critical (8-10):  #DC2626  /* Deep Red */
High (6-7):       #EF4444  /* Bright Red */
Medium (4-5):     #F97316  /* Orange */
Low (1-3):        #FB923C  /* Light Orange */

Dent:             #EA580C  /* Dark Orange */
Cluster:          #F59E0B  /* Amber */
Manufacturing:    #92400E  /* Brown */
```

**Status Colors:**
```css
Growing:   #DC2626  /* Red */
New:       #EF4444  /* Bright Red */
Stable:    #10B981  /* Green */
Resolved:  #6B7280  /* Gray - with strikethrough */
```

### Layout Structure

```
┌─────────────────────────────────────────────────────────┐
│  Header: Pipeline ILI Alignment Tool         [Settings] │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │  UPPER HALF (50% height)                           │ │
│  │  Pipe Visualization                                │ │
│  │                                                     │ │
│  │  Filters: [☑ 2007 Ref] [☐ 2015 Raw] [☑ 2015 Adj]  │ │
│  │                                                     │ │
│  │  Section 51 of 200   |   15,000 - 15,300 ft       │ │
│  │  ┌──────────────────────────────────────────────┐ │ │
│  │  │                                               │ │ │
│  │  │  ╔════╗    ╔════╗    ╔════╗    ╔════╗       │ │ │
│  │  │  ║  ● ║    ║    ║    ║ ●● ║    ║  ● ║       │ │ │
│  │  │  ╚════╝    ╚════╝    ╚════╝    ╚════╝       │ │ │
│  │  │  (PNG segments with SVG markers overlaid)    │ │ │
│  │  └──────────────────────────────────────────────┘ │ │
│  │                                                     │ │
│  │  [← Prev 300ft]  [Jump: ____ft]  [Next 300ft →]  │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌────────────────────────────────────────────────────┐ │
│  │  LOWER HALF (50% height)                           │ │
│  │  Anomaly List & Rankings                           │ │
│  │                                                     │ │
│  │  Sort: [Severity ▼]  Filter: [All Types ▼]        │ │
│  │  Search: [________________]                        │ │
│  │                                                     │ │
│  │  ┌──────────────────────────────────────────────┐ │ │
│  │  │ Severity  Type         Distance    Status   │ │ │
│  │  ├──────────────────────────────────────────────┤ │ │
│  │  │ 🔴 9.0   Metal Loss    15,235 ft   Growing  │ │ │
│  │  │          +30% depth, +3.8%/yr               │ │ │
│  │  ├──────────────────────────────────────────────┤ │ │
│  │  │ 🟠 7.5   Dent          20,456 ft   New      │ │ │
│  │  ├──────────────────────────────────────────────┤ │ │
│  │  │ 🟡 6.5   Metal Loss    15,234 ft   Stable   │ │ │
│  │  ├──────────────────────────────────────────────┤ │ │
│  │  │ ... 2,120 more ...                          │ │ │
│  │  └──────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### Interaction: Click Marker → Detail Panel

**Before Click:**
```
[Pipe 50%]
[List 50%]
```

**After Click:**
```
[Pipe 25%]  ← Shrinks, stays visible
[Detail 75%] ← Slides up from bottom
[List 0%]   ← Hidden
```

**Detail Panel Content:**
```
┌─────────────────────────────────────────────────────────┐
│  Metal Loss Anomaly                            [✕ Close]│
│  Severity: 9.0/10 🔴 CRITICAL                           │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌────────┐  Key Metrics:           Status:             │
│  │   12   │  Distance: 15,234.5 ft  ⚠️ GROWING          │
│  │ 9 ●  3 │  Joint: #428                                │
│  │   6    │  Depth: 45.2% (0.18")   Growth Analysis:    │
│  └────────┘  Length: 12.5"          +30.2% depth change │
│   Clock:     Width: 3.2"            3.78% per year      │
│   2:00                              Severity: 3→9/10    │
│                                                          │
│  Previous Values (2007):                                │
│  Depth: 15.0% | Length: 6.0" | Severity: 3/10          │
│                                                          │
│  Pressure Analysis:                                     │
│  Burst: 1,450 PSI | ERF: 0.85 | RPR: 1.2               │
│                                                          │
│  Recommendations:                                       │
│  • URGENT: Schedule excavation for visual inspection    │
│  • Growth rate exceeds threshold - repair within 6mo    │
│  • Monitor closely in next inspection                   │
│                                                          │
│  [Download Report]  [Export Data]  [Mark for Repair]   │
└─────────────────────────────────────────────────────────┘
```

### Key UX Decisions

**1. Pipe Visualization:**
- ✅ PNG segments with small gaps between them
- ✅ 300 ft per section (optimal for ~8 anomalies/view)
- ✅ Show 5 segments at once (center = current, ±2 = context)
- ✅ Current segment slightly larger (scale: 110%)
- ✅ Adjacent segments faded (opacity: 60%)
- ✅ SVG markers overlaid on PNG background

**2. Navigation:**
- Previous/Next buttons (jump 1 section = 300 ft)
- Jump to distance input (go to specific location)
- Click anomaly in list → auto-scroll pipe to that section
- Smooth transitions (300ms)

**3. Anomaly List:**
- Virtual scrolling (render only visible rows)
- Sort by: severity, distance, type, date
- Filter by: type, severity threshold, status
- Search by: ID, location, joint number
- Click row → scroll pipe + highlight marker

**4. Detail Panel:**
- Slide up from bottom (Framer Motion)
- 75% screen height when open
- Pipe shrinks to 25% but stays visible
- List hidden when detail open
- Click outside or ESC to close
- Smooth slide-down animation

**5. Cross-Section View:**
- Simple SVG circle (pipe viewed from end)
- Clock labels: 12, 3, 6, 9
- Red dot at clock position
- Dotted line from center to defect
- Minimal, clean design

---

## Backend Architecture

### Responsibilities

**Backend Does ALL the Heavy Lifting:**
1. Parse Excel files (handle different column names per year)
2. Normalize data (standardize column names, units)
3. Run alignment algorithm (match welds, calculate corrections)
4. Match anomalies across years
5. Calculate severity scores (with growth penalties)
6. Determine status (new, growing, stable, resolved)
7. Generate downloadable Excel files (aligned + reports)
8. Return processed JSON to frontend

**Frontend is a "Dumb Renderer":**
- Displays pre-computed data
- Handles user interactions (sort, filter, click)
- No complex calculations
- Just visual logic (where to draw markers, etc.)

### API Endpoints

```
POST   /api/upload/reference
POST   /api/upload/comparison
GET    /api/pipeline/data
GET    /api/dataset/{id}/download/aligned
GET    /api/dataset/{id}/download/report
DELETE /api/dataset/{id}
```

### File Storage Structure

```
data/
├── projects/
│   └── proj_abc123/
│       ├── inputs/
│       │   ├── 2007_reference.xlsx
│       │   ├── 2015_raw.xlsx
│       │   └── 2022_raw.xlsx
│       ├── outputs/
│       │   ├── 2015_aligned.xlsx
│       │   ├── 2022_aligned.xlsx
│       │   ├── comparison_2007_vs_2015.xlsx
│       │   └── comparison_2007_vs_2022.xlsx
│       └── cache/
│           └── processed_data.json
```

### Processing Pipeline

```python
# Pseudo-code for backend processing

def process_comparison_file(file, reference_df):
    # 1. Parse & Normalize
    df = parse_excel(file)
    df = normalize_columns(df)
    
    # 2. Extract reference points
    ref_welds = extract_welds(reference_df)
    comp_welds = extract_welds(df)
    
    # 3. Align datasets
    weld_matches = match_welds(ref_welds, comp_welds)
    corrections = calculate_corrections(weld_matches)
    df_aligned = apply_corrections(df, corrections)
    
    # 4. Match anomalies
    ref_anomalies = extract_anomalies(reference_df)
    comp_anomalies = extract_anomalies(df_aligned)
    matches = match_anomalies(ref_anomalies, comp_anomalies)
    
    # 5. Calculate growth & severity
    for match in matches:
        growth = calculate_growth(match.ref, match.comp)
        match.comp.severity = calculate_severity_with_growth(
            match.comp, 
            match.ref, 
            growth
        )
        match.comp.status = determine_status(growth)
    
    # 6. Mark new/resolved
    for anomaly in comp_anomalies:
        if not anomaly.matched:
            anomaly.status = "new"
            anomaly.severity += 2  # New anomaly penalty
    
    for anomaly in ref_anomalies:
        if not anomaly.matched:
            anomaly.status = "resolved"
    
    # 7. Generate outputs
    save_aligned_excel(df_aligned, "2015_aligned.xlsx")
    save_comparison_report(matches, "comparison_2007_vs_2015.xlsx")
    
    # 8. Return JSON for frontend
    return build_json_response(reference_df, df_aligned, matches)
```

---

## Frontend Architecture

### Component Structure

```
src/
├── App.jsx                    # Main app shell
├── components/
│   ├── PipeVisualization.jsx  # Top half - pipe view
│   ├── AnomalyList.jsx        # Bottom half - table
│   ├── DetailPanel.jsx        # Slide-up detail view
│   ├── CrossSectionView.jsx   # SVG clock circle
│   ├── FilterBar.jsx          # Dataset toggles
│   └── GlassCard.jsx          # Reusable glass card
├── hooks/
│   └── usePipelineData.js     # Data fetching hook
└── utils/
    └── calculations.js        # Client-side helpers
```

### State Management

**Simple useState (no Redux needed for hackathon):**

```jsx
function App() {
  // Data
  const [pipelineData, setPipelineData] = useState(null);
  
  // Navigation
  const [currentSection, setCurrentSection] = useState(0);
  
  // Selection
  const [selectedAnomaly, setSelectedAnomaly] = useState(null);
  const [highlightedAnomaly, setHighlightedAnomaly] = useState(null);
  
  // Filters
  const [visibleDatasets, setVisibleDatasets] = useState({
    reference: true,
    raw2015: false,
    aligned2015: true,
    aligned2022: true
  });
  
  // List controls
  const [sortBy, setSortBy] = useState('severity');
  const [filterType, setFilterType] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
}
```

### Key Frontend Logic

**What Frontend DOES Calculate:**

```javascript
// 1. Visual positioning
const markerX = ((anomaly.distance_ft - sectionStart) / sectionSize) * 100;

// 2. Marker sizing
const markerRadius = 4 + (anomaly.severity_score / 2);

// 3. Filter visible anomalies
const visibleAnomalies = anomalies.filter(a => 
  a.distance_ft >= viewStart && a.distance_ft <= viewEnd
);

// 4. Sort for display
const sorted = [...anomalies].sort((a, b) => 
  sortBy === 'severity' ? b.severity_score - a.severity_score :
  sortBy === 'distance' ? a.distance_ft - b.distance_ft :
  0
);

// 5. Clock position to angle
const angle = (hours * 30 + minutes * 0.5 - 90) * (Math.PI / 180);
```

**What Frontend DOES NOT Do:**
- ❌ Parse Excel
- ❌ Align datasets
- ❌ Match anomalies
- ❌ Calculate severity
- ❌ Determine growth

---

## API Specification

### POST /api/upload/reference

Upload first dataset, set as reference baseline.

**Request:**
```http
POST /api/upload/reference
Content-Type: multipart/form-data

file: pipeline_2007.xlsx
```

**Response:**
```json
{
  "status": "success",
  "reference": {
    "id": "ref_001",
    "filename": "pipeline_2007.xlsx",
    "year": 2007,
    "anomaly_count": 711,
    "weld_count": 1603
  }
}
```

### POST /api/upload/comparison

Upload additional dataset for comparison.

**Request:**
```http
POST /api/upload/comparison
Content-Type: multipart/form-data

file: pipeline_2015.xlsx
```

**Response:**
```json
{
  "status": "success",
  "processing": true,
  "estimated_time_seconds": 30
}
```

### GET /api/pipeline/data

Get all processed data for visualization.

**Response:** (See "Output Data Structure" section above)

### GET /api/dataset/{id}/download/aligned

Download aligned Excel file.

**Response:** Excel file download

### GET /api/dataset/{id}/download/report

Download comparison report.

**Response:** Excel file download

---

## Implementation Details

### Pipe Visualization Implementation

**Using PNG Segments:**

```jsx
function PipeVisualization({ data, currentSection }) {
  const sectionSize = 300; // ft per view
  const segmentsToShow = 5; // Show 5 at once
  
  const centerSegment = currentSection;
  const visibleSegments = [
    centerSegment - 2,
    centerSegment - 1,
    centerSegment,
    centerSegment + 1,
    centerSegment + 2
  ].filter(i => i >= 0 && i < 200);

  return (
    <div className="flex gap-4 items-center justify-center">
      {visibleSegments.map(segmentIndex => {
        const isCurrent = segmentIndex === currentSection;
        const segmentStart = segmentIndex * sectionSize;
        const segmentEnd = segmentStart + sectionSize;
        
        // Filter anomalies in this segment
        const segmentAnomalies = data?.anomalies?.filter(a =>
          a.distance_ft >= segmentStart && a.distance_ft < segmentEnd
        ) || [];

        return (
          <div
            key={segmentIndex}
            className={`relative transition-all ${
              isCurrent ? 'scale-110 z-10' : 'scale-100 opacity-60'
            }`}
            style={{ width: '240px' }}
          >
            {/* PNG Background */}
            <img
              src="/pipe-segment.png"
              alt={`Segment ${segmentIndex}`}
              className="w-full h-auto"
            />

            {/* SVG Overlay */}
            <svg className="absolute inset-0 w-full h-full">
              {segmentAnomalies.map(anomaly => {
                const relativePos = 
                  ((anomaly.distance_ft - segmentStart) / sectionSize) * 100;

                return (
                  <circle
                    key={anomaly.id}
                    cx={`${relativePos}%`}
                    cy="50%"
                    r={4 + anomaly.severity_score / 2}
                    fill={anomaly.marker_color}
                    stroke="white"
                    strokeWidth="2"
                    className="cursor-pointer hover:scale-125"
                    onClick={() => onMarkerClick(anomaly)}
                  />
                );
              })}
            </svg>

            {/* Label */}
            <div className="absolute bottom-2 text-center w-full">
              <span className="bg-black/50 px-2 py-1 rounded text-white text-xs">
                {segmentStart.toLocaleString()} - {segmentEnd.toLocaleString()} ft
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
```

### Detail Panel with Framer Motion

```jsx
import { motion, AnimatePresence } from 'framer-motion';

function App() {
  const [selectedAnomaly, setSelectedAnomaly] = useState(null);
  const detailPanelOpen = !!selectedAnomaly;

  return (
    <div className="h-screen flex flex-col">
      {/* Pipe - shrinks when detail open */}
      <motion.div 
        animate={{ height: detailPanelOpen ? '25%' : '50%' }}
        transition={{ duration: 0.3 }}
        className="border-b"
      >
        <PipeVisualization />
      </motion.div>

      {/* List - hidden when detail open */}
      <motion.div 
        animate={{ height: detailPanelOpen ? '0%' : '50%' }}
        transition={{ duration: 0.3 }}
        className="overflow-hidden"
      >
        <AnomalyList />
      </motion.div>

      {/* Detail Panel - slides up */}
      <AnimatePresence>
        {selectedAnomaly && (
          <motion.div
            initial={{ y: '100%' }}
            animate={{ y: 0 }}
            exit={{ y: '100%' }}
            transition={{ type: 'spring', damping: 30, stiffness: 300 }}
            className="fixed bottom-0 inset-x-0 h-3/4 bg-slate-900/95 backdrop-blur-xl"
          >
            <DetailPanel 
              anomaly={selectedAnomaly}
              onClose={() => setSelectedAnomaly(null)}
            />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
```

### Cross-Section SVG

```jsx
function CrossSectionView({ clockPosition, severity }) {
  const [hours, minutes] = clockPosition.split(':').map(Number);
  const angle = (hours * 30 + minutes * 0.5 - 90) * (Math.PI / 180);
  
  const radius = 60;
  const centerX = 75;
  const centerY = 75;
  
  const markerX = centerX + radius * Math.cos(angle);
  const markerY = centerY + radius * Math.sin(angle);
  
  const markerColor = severity >= 8 ? '#DC2626' : 
                      severity >= 6 ? '#EF4444' : '#F97316';
  
  return (
    <svg width="150" height="150" viewBox="0 0 150 150">
      {/* Pipe circle */}
      <circle cx="75" cy="75" r="60" fill="none" stroke="#9CA3AF" strokeWidth="3"/>
      
      {/* Clock labels */}
      <text x="75" y="20" textAnchor="middle" fontSize="12" fill="#6B7280">12</text>
      <text x="130" y="80" textAnchor="middle" fontSize="12" fill="#6B7280">3</text>
      <text x="75" y="145" textAnchor="middle" fontSize="12" fill="#6B7280">6</text>
      <text x="20" y="80" textAnchor="middle" fontSize="12" fill="#6B7280">9</text>
      
      {/* Defect marker */}
      <circle cx={markerX} cy={markerY} r="8" fill={markerColor} stroke="white" strokeWidth="2"/>
      
      {/* Line to defect */}
      <line 
        x1="75" y1="75" x2={markerX} y2={markerY} 
        stroke={markerColor} strokeWidth="1" strokeDasharray="3,3" opacity="0.5"
      />
    </svg>
  );
}
```

### Glassmorphism Styling

```jsx
// Reusable glass card component
function GlassCard({ children, className = "" }) {
  return (
    <div className={`
      bg-white/5 
      backdrop-blur-xl 
      border border-white/10 
      rounded-2xl 
      shadow-2xl
      ${className}
    `}>
      {children}
    </div>
  );
}

// Usage
<GlassCard className="p-6">
  <h2>Pipe Visualization</h2>
  {/* Content */}
</GlassCard>
```

---

## File Structure

```
pipeline-ili-alignment/
├── frontend/
│   ├── public/
│   │   └── pipe-segment.png          ← Your pipe PNG
│   ├── src/
│   │   ├── components/
│   │   │   ├── PipeVisualization.jsx
│   │   │   ├── AnomalyList.jsx
│   │   │   ├── DetailPanel.jsx
│   │   │   ├── CrossSectionView.jsx
│   │   │   ├── FilterBar.jsx
│   │   │   └── GlassCard.jsx
│   │   ├── hooks/
│   │   │   └── usePipelineData.js
│   │   ├── utils/
│   │   │   └── calculations.js
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── postcss.config.js
│
├── backend/
│   ├── app/
│   │   ├── main.py                   ← FastAPI app
│   │   ├── routers/
│   │   │   ├── upload.py
│   │   │   └── pipeline.py
│   │   ├── services/
│   │   │   ├── alignment.py          ← Alignment algorithm
│   │   │   ├── matching.py           ← Anomaly matching
│   │   │   ├── severity.py           ← Severity calculation
│   │   │   └── excel_processor.py    ← Excel parsing
│   │   ├── models/
│   │   │   └── schemas.py
│   │   └── utils/
│   │       ├── normalize.py          ← Column normalization
│   │       └── file_storage.py
│   ├── data/                         ← File storage
│   │   └── projects/
│   ├── requirements.txt
│   └── README.md
│
├── data/                             ← Shared data folder
│   ├── ILIDataV2.xlsx               ← Sample data
│   └── README.md
│
└── README.md                         ← Project overview
```

---

## Next Steps

### Development Timeline (12 hours)

**Hour 0-1: Setup**
- [ ] Create frontend (Vite + React)
- [ ] Install dependencies (Tailwind, Framer Motion)
- [ ] Setup backend (FastAPI)
- [ ] Create file structure
- [ ] Test basic connectivity

**Hour 1-4: Backend Core**
- [ ] Excel parsing (handle all 3 year formats)
- [ ] Column normalization
- [ ] Girth weld extraction
- [ ] Basic alignment algorithm
- [ ] Anomaly matching (simple version)
- [ ] Severity calculation

**Hour 4-7: Frontend Core**
- [ ] Main layout (50/50 split)
- [ ] PNG pipe visualization
- [ ] SVG marker overlay
- [ ] Navigation (prev/next)
- [ ] Anomaly list (table)
- [ ] Sort/filter functionality

**Hour 7-9: Integration**
- [ ] Connect frontend to backend API
- [ ] Test with real data
- [ ] Fix bugs
- [ ] Refine alignment algorithm

**Hour 9-11: Polish**
- [ ] Detail panel with Framer Motion
- [ ] Cross-section view
- [ ] Glassmorphism styling
- [ ] Smooth animations
- [ ] Error handling

**Hour 11-12: Demo Prep**
- [ ] Test complete workflow
- [ ] Prepare demo script
- [ ] Create sample scenarios
- [ ] Screenshot key features
- [ ] Practice pitch

### Priority Features (MVP)

**MUST HAVE:**
1. ✅ Upload reference dataset
2. ✅ Upload comparison dataset
3. ✅ Basic alignment (even if simple)
4. ✅ Pipe visualization with markers
5. ✅ Anomaly list with sorting
6. ✅ Click marker → show details
7. ✅ Download aligned file

**NICE TO HAVE:**
1. ⭐ Sophisticated alignment algorithm
2. ⭐ Growth rate calculations
3. ⭐ Animated slide-up panel
4. ⭐ Multiple comparison datasets
5. ⭐ Filter by type/severity
6. ⭐ Cross-section visualization

**IF TIME:**
1. 🎯 Comparison reports (Excel)
2. 🎯 Toggle raw vs aligned view
3. 🎯 Search functionality
4. 🎯 Export specific sections
5. 🎯 Keyboard shortcuts

### Testing Checklist

**Data Processing:**
- [ ] Parse 2007 Excel correctly
- [ ] Parse 2015 Excel correctly
- [ ] Parse 2022 Excel correctly
- [ ] Normalize column names
- [ ] Extract girth welds
- [ ] Match welds between datasets
- [ ] Align anomaly positions
- [ ] Match anomalies
- [ ] Calculate severity scores
- [ ] Detect growth

**UI/UX:**
- [ ] Load data on startup
- [ ] Display pipe with segments
- [ ] Show markers at correct positions
- [ ] Click marker opens detail
- [ ] Detail panel slides smoothly
- [ ] List sorts correctly
- [ ] Filters work
- [ ] Search works
- [ ] Navigation works
- [ ] Mobile responsive (bonus)

**Integration:**
- [ ] Upload file succeeds
- [ ] Processing completes
- [ ] Data displays correctly
- [ ] Download files work
- [ ] Error messages show
- [ ] Loading states work

### Demo Script

**Opening (30 seconds):**
"Pipeline operators spend weeks manually aligning inspection data from different years. We automated it."

**Demo (3 minutes):**
1. Upload 2007 reference → "This is our baseline"
2. Upload 2015 comparison → "Watch it align automatically"
3. Show pipe visualization → "Here's the entire 60,000 ft pipeline"
4. Click growing anomaly → "This defect grew 30% - severity escalated from 3 to 9"
5. Show comparison report → "Downloadable for regulatory compliance"

**Closing (30 seconds):**
"What took weeks now takes minutes. Engineers get accurate, aligned data and actionable insights immediately."

### Key Differentiators

**What makes this special:**
1. 🎯 **Automatic alignment** - no manual weld matching
2. 🎯 **Growth detection** - severity escalates with growth
3. 🎯 **Visual validation** - see alignment quality immediately
4. 🎯 **Production-ready outputs** - Excel files engineers can use
5. 🎯 **Beautiful UX** - not typical enterprise software

### Resources

**Data:**
- ILIDataV2.xlsx (provided)
- Pipe segment PNG (provided)

**Documentation:**
- This file (CLAUDE.md)
- API docs at http://localhost:8000/docs (auto-generated by FastAPI)

**References:**
- ASME B31.8S (Pipeline Integrity Management)
- API 1163 (ILI Systems Qualification)

---

## Important Notes

### Critical Assumptions

1. **Girth welds are consistent** - Used as reference points for alignment
2. **Clock position format varies** - Handle both "HH:MM" and decimal
3. **Column names differ by vendor** - Need robust normalization
4. **Odometer drift is relatively linear** - Between weld pairs
5. **Similar anomalies are close** - Within 10 ft after alignment

### Known Limitations

1. **No ML matching (yet)** - Using rule-based algorithm for hackathon
2. **Linear interpolation** - More sophisticated methods possible
3. **Single pipeline** - Not handling branches/laterals
4. **English units only** - No metric conversion
5. **No authentication** - Single-user demo

### Future Enhancements

**Post-Hackathon:**
1. Machine learning for anomaly matching
2. Non-linear alignment (DTW, ICP)
3. Multi-pipeline support
4. Real-time collaboration
5. Mobile app
6. Cloud deployment
7. Database for caching
8. User authentication
9. Audit trails
10. Integration with GIS systems

---

## Contact & Support

**For Questions:**
- Reference this CLAUDE.md file
- Check API docs: http://localhost:8000/docs
- Sample data: data/ILIDataV2.xlsx

**Quick Commands:**

```bash
# Frontend
cd frontend
npm install
npm run dev

# Backend
cd backend
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload

# Access
Frontend: http://localhost:5173
Backend API: http://localhost:8000
API Docs: http://localhost:8000/docs
```

---

**Good luck with your hackathon! 🚀**

This tool solves a real problem that costs the industry millions in manual labor and potential safety risks. You've got a solid architecture and clear path to implementation. Focus on the MVP, polish what works, and demonstrate the value clearly. The judges will see the potential!
