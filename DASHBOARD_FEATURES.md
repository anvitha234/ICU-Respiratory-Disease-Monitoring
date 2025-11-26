# ICU Dashboard - Complete Feature Guide

## 🎨 Visual Design Overview

The dashboard implements a **dense, analytical hospital command center** aesthetic with a light theme optimized for clinical environments.

---

## 📐 Layout Structure

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🏥 ICU Patient Monitoring Command Center    [Connected] [5 Patients]   │
├─────────────┬────────────────────────────────────┬──────────────────────┤
│             │                                    │                      │
│   PATIENT   │        DETAILED CHARTS             │   RISK ANALYSIS      │
│    LIST     │      (Selected Patient)            │   & RECOMMENDATIONS  │
│             │                                    │                      │
│  [Card 1]   │  ┌──────────────────────────────┐ │  ┌─────────────────┐ │
│  [Card 2]   │  │  Heart Rate (HR)             │ │  │ Disease Risks   │ │
│  [Card 3]   │  │  [Line Chart]                │ │  │ [Bar Chart]     │ │
│  [Card 4]   │  └──────────────────────────────┘ │  └─────────────────┘ │
│  [Card 5]   │                                    │                      │
│  [Card 6]   │  ┌──────────────────────────────┐ │  ┌─────────────────┐ │
│   ⋮         │  │  Oxygenation: SpO₂ & FiO₂    │ │  │ SHAP Features   │ │
│             │  │  [Dual Line Chart]           │ │  │ [Bar Chart]     │ │
│ (Scrollable)│  └──────────────────────────────┘ │  └─────────────────┘ │
│             │                                    │                      │
│             │  ┌──────────────────────────────┐ │  ┌─────────────────┐ │
│             │  │  Ventilation: ETCO₂ & RR     │ │  │ Recommendation  │ │
│             │  │  [Dual Axis Chart]           │ │  │ [Text Box]      │ │
│             │  └──────────────────────────────┘ │  └─────────────────┘ │
│             │                                    │                      │
│             │  ┌──────────────────────────────┐ │                      │
│             │  │  Hemodynamics: MAP & S/F     │ │                      │
│             │  │  [Dual Axis Chart]           │ │   (Scrollable)       │
│             │  └──────────────────────────────┘ │                      │
│             │                                    │                      │
└─────────────┴────────────────────────────────────┴──────────────────────┘
     320px                  1fr (flex)                      380px
```

---

## 🎯 Left Panel: Patient List (320px wide)

### Features:
- **Scrollable vertical list** of all active patients
- **Information-dense cards** with maximum data visibility
- **Real-time updates** via WebSocket

### Patient Card Components:

```
┌──────────────────────────────────────┐
│ PatientID: a1b2c3d4  [🟢 STABLE]    │
│ ────────────────────────────────────  │
│  HR    SpO₂   MAP                    │
│  78    96%    82                     │
│                                      │
│  RR    FiO₂   ETCO₂                  │
│  16    40%    38                     │
│                                      │
│ → ARDS: 65%                          │
└──────────────────────────────────────┘
```

### Status Badge Colors:
- 🟢 **Stable** - Green (#d1fae5 bg, #065f46 text)
- 🟡 **Concerning** - Amber (#fef3c7 bg, #92400e text)
- 🔴 **Critical** - Red (#fee2e2 bg, #991b1b text)
- ⚪ **Unknown** - Gray (#e5e7eb bg, #374151 text)

### Vital Signs Color Coding:
- **Red (Alert)**: Out of critical range
  - HR: <40 or >140 bpm
  - SpO₂: <88%
  - MAP: <60 or >110 mmHg
- **Orange (Warning)**: Near limits
  - HR: 40-50 or 120-140 bpm
  - SpO₂: 88-92%
  - MAP: 60-65 or 100-110 mmHg
- **Green (Normal)**: Within acceptable range

### Trend Indicators:
- **↗ Worsening** - Red, risk probability increasing
- **→ Stable** - Gray, risk probability unchanged
- **↘ Improving** - Green, risk probability decreasing
- **• Insufficient Data** - Gray dot

---

## 📊 Center Panel: Detailed Time-Series Charts

### Chart 1: Heart Rate (HR)
**Type:** Line chart  
**Y-Axis:** 40-160 bpm  
**Color:** Red (#ef4444)  
**Features:**
- Filled area under curve
- Smooth tension (0.3)
- Interactive tooltips
- Real-time updates with 750ms animation

### Chart 2: Oxygenation (SpO₂ & FiO₂)
**Type:** Dual-line chart  
**Y-Axis:** 0-100%  
**Colors:**
- SpO₂: Blue (#3b82f6)
- FiO₂: Purple (#8b5cf6)  
**Features:**
- Two datasets on same scale
- Legend shows both metrics
- Filled areas for trend visibility

### Chart 3: Ventilation (ETCO₂ & RR)
**Type:** Dual-axis line chart  
**Y-Axes:**
- Left: ETCO₂ (mmHg)
- Right: Respiratory Rate (breaths/min)  
**Colors:**
- ETCO₂: Green (#10b981)
- RR: Orange (#f59e0b)  
**Features:**
- Independent scales
- Different units properly labeled
- Both curves visible simultaneously

### Chart 4: Hemodynamics (MAP & S/F Ratio)
**Type:** Dual-axis line chart  
**Y-Axes:**
- Left: MAP (mmHg)
- Right: S/F Ratio  
**Colors:**
- MAP: Pink (#ec4899)
- S/F Ratio: Cyan (#06b6d4)  
**Features:**
- Critical for assessing perfusion and oxygenation efficiency
- S/F ratio (SpO₂/FiO₂) analogous to P/F ratio

### Chart Configuration:
- **Responsive:** Auto-adjusts to panel width
- **Grid Lines:** Subtle gray (#e2e8f0), thin (0.5px)
- **Font Sizes:** 
  - Labels: 10px
  - Axis ticks: 9px
  - Legends: 10px bold
- **Point Radius:** 2px (normal), 4px (hover)
- **History:** Last 100 readings per patient
- **Update Rate:** Real-time via WebSocket

---

## 🔍 Right Panel: Risk Analysis (380px wide)

### Section 1: Disease Risk Probabilities

**Chart Type:** Horizontal bar chart  
**Diseases Tracked (5 models):**
1. **ARDS** - Acute Respiratory Distress Syndrome
2. **Hypercapnic RF** - Hypercapnic Respiratory Failure
3. **Asthma/COPD** - Exacerbation with air trapping
4. **PE-like** - Pulmonary Embolism-like physiology
5. **Shock-like** - Shock-like hypotension

**Color Coding:**
- **Red (#ef4444)**: Probability ≥ 70% (High Risk)
- **Orange (#f59e0b)**: Probability 50-69% (Moderate Risk)
- **Yellow (#fbbf24)**: Probability 30-49% (Low Risk)

**Features:**
- Bars sorted by probability (highest to lowest)
- Percentage labels on tooltips
- 0-100% scale
- Real-time updates

### Section 2: SHAP Feature Importance

**Chart Type:** Horizontal bar chart  
**Shows:** Top 8 contributing features from SHAP analysis

**Color Coding:**
- **Red (#ef4444)**: Positive SHAP value (increases risk)
- **Blue (#3b82f6)**: Negative SHAP value (decreases risk)

**Features:**
- Feature names simplified for readability
- Bars show magnitude of contribution
- Tooltip explains impact direction
- Updates when primary disease alert changes

**Example Features:**
- `SPO2` → SpO₂
- `VENT_RR` → Respiratory Rate
- `ETCO2` → End-tidal CO₂
- `MAP_combined` → Mean Arterial Pressure

### Section 3: Clinical Recommendation

**Type:** Highlighted text box  
**Background:** Amber gradient (#fef3c7 to #fde68a)  
**Border:** 4px solid orange (#f59e0b) on left  
**Font:** 12px, line-height 1.5

**Content Source:** Gemini 2.5 Flash AI model

**Example:**
```
Recommendation: Increase FiO₂ to 60%, consider PEEP 
adjustment, and obtain urgent chest X-ray to assess 
ARDS progression. Monitor SpO₂ closely.
```

**Constraints:**
- < 20 words (concise, actionable)
- Focuses on immediate interventions
- Addresses oxygenation, ventilation, or hemodynamics
- Safety-focused (conservative recommendations)

---

## 🔄 Real-Time Update Mechanism

### WebSocket Connection:
```javascript
ws://localhost:8081/ws
```

### Message Types:

**1. Initial State** (on connection):
```json
{
  "type": "initial_state",
  "patients": { ... },
  "history": { ... }
}
```

**2. Patient Update** (real-time):
```json
{
  "type": "patient_update",
  "patient_id": "a1b2c3d4",
  "data": {
    "patient_data": { ... },
    "alerts": [ ... ],
    "primary_alert": { ... },
    "agent_status": "Concerning",
    "risk_trend": "worsening",
    "agent_recommendation": "..."
  }
}
```

### Update Frequency:
- **Producer**: 20 records/second (50ms delay)
- **Dashboard**: Real-time as messages arrive
- **Charts**: 750ms animation duration
- **History**: 100 readings kept per patient

### Connection Resilience:
- Auto-reconnect every 3 seconds if disconnected
- Visual indicator in header (🟢 Connected / 🔴 Disconnected)
- Toast notification on disconnect

---

## 🎨 Design System

### Colors:

**Primary Palette:**
- Navy Blue (Header): `#1e3a5f` to `#2d5a7b`
- Background Gray: `#e8eef3` to `#f4f7fa`
- Card White: `#ffffff`
- Border Gray: `#e2e8f0`

**Status Colors:**
- Success Green: `#4ade80`, `#16a34a`, `#059669`
- Warning Amber: `#fbbf24`, `#f59e0b`, `#d97706`
- Critical Red: `#ef4444`, `#dc2626`, `#991b1b`
- Info Blue: `#3b82f6`, `#2563eb`, `#1d4ed8`

**Chart Colors:**
- HR: Red `#ef4444`
- SpO₂: Blue `#3b82f6`
- FiO₂: Purple `#8b5cf6`
- ETCO₂: Green `#10b981`
- RR: Orange `#f59e0b`
- MAP: Pink `#ec4899`
- S/F: Cyan `#06b6d4`

### Typography:

**Font Family:**
```css
font-family: 'Inter', 'Segoe UI', -apple-system, 
             BlinkMacSystemFont, sans-serif;
```

**Font Sizes:**
- Header Title: 20px bold
- Panel Headers: 13px bold uppercase
- Patient ID: 13px bold monospace (Consolas)
- Vital Labels: 10px semibold
- Vital Values: 13px bold monospace
- Chart Titles: 12px bold uppercase
- Chart Labels: 9-10px
- Recommendation: 12px medium

**Letter Spacing:**
- Headers: 0.5px (uppercase text)
- Body: Normal
- Patient IDs: Normal (monospace)

### Spacing:

**Grid Gaps:**
- Main columns: 16px
- Card spacing: 8px
- Chart sections: 16px

**Padding:**
- Header: 12px vertical, 24px horizontal
- Panel headers: 14px vertical, 16px horizontal
- Cards: 12-16px
- Chart containers: 14px

**Border Radius:**
- Large cards: 12px
- Small cards: 8px
- Badges: 12px (pill shape)
- Recommendation box: 6px

---

## 📱 Responsive Behavior

### Minimum Recommended Resolution:
- **1440px × 900px** (laptop screen)
- **1920px × 1080px** optimal (desktop)

### Column Behavior:
- Left Panel: Fixed 320px
- Right Panel: Fixed 380px
- Center Panel: Flexible (1fr)
- Total minimum width: ~1200px

### Chart Responsiveness:
- `maintainAspectRatio: false`
- Fixed heights: 180px (time-series), 240px (risk charts)
- Auto-width to container
- Scrollable on overflow

---

## ⚡ Performance Optimizations

### Chart Animations:
- Duration: 750ms (smooth but not sluggish)
- Easing: `easeInOutQuart` (professional feel)
- Point rendering: Minimal (2px radius)
- Line smoothing: Tension 0.3 (not too curvy)

### Data Management:
- **History limit**: 100 readings per patient
- **Memory efficient**: Old data auto-pruned
- **WebSocket**: Efficient binary protocol
- **Chart updates**: Incremental (not full redraw)

### Browser Compatibility:
- **Tested:** Chrome, Edge, Firefox
- **Requirements:** ES6+ JavaScript, WebSocket support
- **Chart.js:** v4.4.0 (latest stable)

---

## 🚀 Advanced Features

### 1. Multi-Patient Monitoring
- Unlimited simultaneous patients
- Automatic patient discovery
- Sorted by severity (Critical → Concerning → Stable)

### 2. Historical Trend Analysis
- Up to 100 data points per chart
- Smooth transitions when new data arrives
- Zoom/pan capabilities (Chart.js default)

### 3. AI-Powered Insights
- Gemini 2.5 Flash integration
- Context-aware recommendations
- Multi-disease risk assessment
- SHAP explainability for transparency

### 4. Clinical Decision Support
- Real-time alerts
- Trend detection (worsening/improving/stable)
- Feature importance visualization
- Actionable recommendations

---

## 🔐 Future Enhancements

### Potential Additions:
- [ ] User authentication & role-based access
- [ ] Persistent data storage (PostgreSQL/TimescaleDB)
- [ ] Export reports (PDF/CSV)
- [ ] Customizable alert thresholds
- [ ] Multi-language support
- [ ] Mobile-responsive layout
- [ ] Dark mode toggle
- [ ] Sound alerts for critical events
- [ ] Medication tracking integration
- [ ] Lab results overlay

---

## 📖 Technical Stack

**Frontend:**
- HTML5
- CSS3 (Custom, no framework)
- Vanilla JavaScript (ES6+)
- Chart.js 4.4.0
- WebSocket API

**Backend:**
- Python 3.9+
- aiohttp (async web server)
- Kafka Python client
- Google Gemini AI SDK

**Infrastructure:**
- Apache Kafka (message broker)
- Docker (Kafka/Zookeeper)
- WebSocket (real-time communication)

---

**Dashboard Version:** 1.0  
**Last Updated:** Nov 2025  
**Design Philosophy:** Dense, analytical, professional - like a real ICU command center 🏥

