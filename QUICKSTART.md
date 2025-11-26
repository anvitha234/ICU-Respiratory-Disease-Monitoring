# ICU Dashboard - Quick Start Guide

## 🚀 Quick Start (Windows)

### Prerequisites Check
- [ ] Docker Desktop installed and running
- [ ] Python 3.9+ installed
- [ ] Google API Key obtained ([Get one here](https://makersuite.google.com/app/apikey))

### One-Command Startup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set your Google API key:**
   ```bash
   set GOOGLE_API_KEY=your_actual_api_key_here
   ```

3. **Run the startup script:**
   ```bash
   start_dashboard.bat
   ```

4. **Access the dashboard:**
   - Wait 20-30 seconds for all services to initialize
   - Open your browser: **http://localhost:8081**
---

## 📊 What You'll See

### Dashboard Features

**Left Panel - Patient List:**
- Real-time patient cards with vital signs
- Color-coded status badges (Stable 🟢 / Concerning 🟡 / Critical 🔴)
- Mini vital signs grid (HR, SpO₂, MAP, RR, FiO₂, ETCO₂)
- Risk trend indicators (↗ Worsening / → Stable / ↘ Improving)

**Center Panel - Detailed Analytics:**
- **Heart Rate (HR)** - Time-series chart
- **Oxygenation** - SpO₂ and FiO₂ dual-line chart
- **Ventilation** - ETCO₂ and Respiratory Rate
- **Hemodynamics** - MAP and S/F Ratio

**Right Panel - AI Analysis:**
- **Disease Risk Probabilities** - Bar chart for 5 disease models:
  - ARDS (Acute Respiratory Distress Syndrome)
  - Hypercapnic Respiratory Failure
  - Asthma/COPD Exacerbation
  - Pulmonary Embolism-like Physiology
  - Shock-like Hypotension
- **SHAP Feature Importance** - Top 8 contributing features
- **AI-Powered Clinical Recommendations** - Gemini-generated actionable advice

---

## 🔧 Manual Startup (Step-by-Step)

If you prefer to start services manually or need to debug:

### Terminal 1: Kafka Infrastructure
```bash
cd src
docker-compose up
```

### Terminal 2: Data Producer
```bash
cd src/data_pl
python dynamic_patient_producer.py
```

### Terminal 3: Processing Consumer
```bash
cd src/data_pl
python processing_consumer.py
```

### Terminal 4: ML Consumer
```bash
cd src/data_pl
python ml_consumer.py
```

### Terminal 5: Agent Consumer (Needs API Key!)
```bash
cd src/data_pl
set GOOGLE_API_KEY=your_api_key_here
python agent_consumer.py
```

### Terminal 6: Dashboard Server
```bash
cd src/dashboard
python dashboard_server.py
```

---

## 📡 Data Pipeline Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                     ICU Monitoring Pipeline                      │
└─────────────────────────────────────────────────────────────────┘

  Raw Patient Data (CSV)
         │
         ▼
  [dynamic_patient_producer.py]
         │
         ▼ Kafka Topic: vitals_raw
         │
         ▼
  [processing_consumer.py] ──► Feature Engineering
         │                      (SF_ratio, MAP_combined, etc.)
         ▼ Kafka Topic: vitals_enriched
         │
         ▼
  [ml_consumer.py] ──────────► 5 Disease Models (Random Forest)
         │                      + SHAP Explanations
         ▼ Kafka Topic: alerts_explained
         │
         ▼
  [agent_consumer.py] ────────► Gemini AI (Clinical Recommendations)
         │                      + Risk Trend Analysis
         ▼ Kafka Topic: dashboard_recommendations
         │
         ▼
  [dashboard_server.py] ──────► WebSocket Streaming
         │
         ▼
   Browser Dashboard (http://localhost:8081)
```

---

## 🎨 Dashboard Design

### Visual Design Principles
- **Light Theme**: Soft gray background with white cards
- **High Information Density**: Multiple charts and metrics per view
- **Color Coding**:
  - 🟢 Green: Stable/Normal
  - 🟡 Amber: Concerning/Warning
  - 🔴 Red: Critical/Alert
- **Smooth Animations**: Charts update with 750ms easing transitions
- **Responsive Layout**: Three-column grid design
- **Professional Typography**: Inter/Segoe UI fonts, small but readable

### Chart Technology
- **Chart.js 4.4.0** for all visualizations
- Real-time updates via WebSocket
- Smooth animations for data transitions
- Interactive tooltips and legends

---

## ❓ Troubleshooting

### "Kafka connection failed"
- Ensure Docker Desktop is running
- Check if Kafka is up: `docker ps` should show kafka and zookeeper containers
- Wait 30 seconds after `docker-compose up` before starting other services

### "GOOGLE_API_KEY not set"
- Set the environment variable in the SAME terminal where you run agent_consumer.py
- For Windows CMD: `set GOOGLE_API_KEY=your_key`
- For PowerShell: `$env:GOOGLE_API_KEY="your_key"`

### "No patients showing up"
- Wait 10-15 seconds after all services start
- Check that all 5 Python services are running without errors
- Refresh the browser (F5)

### "WebSocket disconnected"
- Check if dashboard_server.py is still running
- Verify port 8081 is not blocked by firewall
- The dashboard will auto-reconnect every 3 seconds

### "Charts not rendering"
- Ensure JavaScript is enabled in browser
- Try a different browser (Chrome/Edge recommended)
- Check browser console (F12) for errors

---

## 📊 Sample Patient Data

The system uses real ICU lung monitoring data with:
- **~50,000 time-series records**
- **3-second sampling intervals**
- **17 vital signs and ventilator parameters**
- **Multiple patient IDs** with varying risk profiles

---

## 🛑 Stopping the System

### Quick Stop (Windows)
Close all the terminal windows that were opened by the startup script.

### Stop Docker Services
```bash
cd src
docker-compose down
```

---

## 📝 Notes

- **First Run**: May take 30-40 seconds for all services to fully connect
- **Data Streaming**: Producer runs through dataset once (single-pass mode)
- **Real-time Updates**: Dashboard updates automatically via WebSocket
- **Memory Usage**: System stores last 100 readings per patient in memory
- **Model Performance**: ML inference runs on CPU, ~50-100ms per prediction

---

## 🎯 Next Steps

1. **Customize Thresholds**: Edit `ml_consumer.py` to adjust disease probability thresholds
2. **Add More Models**: Extend `MODELS_CONFIG` in `ml_consumer.py`
3. **Enhance UI**: Modify `dashboard.html` for additional visualizations
4. **Deploy**: Configure for production with proper database and authentication

---

**Happy Monitoring! 🏥📊**

