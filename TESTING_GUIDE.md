# ICU Dashboard - Testing & Verification Guide

## ✅ Pre-Flight Checklist

Before starting the dashboard, verify these requirements:

### 1. Docker Desktop
```bash
# Check if Docker is running
docker --version
docker ps

# Expected output: Docker version XX.XX.XX and empty/running container list
```

### 2. Python Environment
```bash
# Check Python version (3.9+ required)
python --version

# Install dependencies
pip install -r requirements.txt

# Verify key packages
python -c "import kafka; print('Kafka:', kafka.__version__)"
python -c "import pandas; print('Pandas:', pandas.__version__)"
python -c "import google.generativeai; print('Gemini: OK')"
```

### 3. Google API Key
```bash
# Windows CMD
echo %GOOGLE_API_KEY%

# Windows PowerShell
echo $env:GOOGLE_API_KEY

# Linux/Mac
echo $GOOGLE_API_KEY

# Should output your API key (not empty!)
```

### 4. Data Files
```bash
# Verify CSV data exists
dir src\clean_lung_timeseries_3s_final.csv    # Windows
ls -lh src/clean_lung_timeseries_3s_final.csv  # Linux/Mac

# Verify ML models exist
dir src\models\*.pkl    # Windows
ls src/models/*.pkl     # Linux/Mac

# Expected: 5 model files (ards, hypercapnia, asthma_copd, pe_like, shock_like)
```

---

## 🚦 Step-by-Step Verification

### Step 1: Start Kafka Infrastructure

```bash
cd src
docker-compose up -d
```

**Verification:**
```bash
# Check containers are running
docker ps

# Expected output:
# - kafka container (running)
# - zookeeper container (running)

# Check Kafka logs
docker logs src-kafka-1

# Should see: "started (kafka.server.KafkaServer)"
```

**Wait 30 seconds** for Kafka to fully initialize.

**Troubleshooting:**
- If containers not running: `docker-compose down` then `docker-compose up -d`
- If port conflicts: Check if ports 9092, 2181 are free
- If Docker errors: Restart Docker Desktop

---

### Step 2: Start Data Producer

**Terminal 1:**
```bash
cd src/data_pl
python dynamic_patient_producer.py
```

**Expected Output:**
```
Kafka Producer connected successfully.
Loading data from ...\clean_lung_timeseries_3s_final.csv ...
Loaded 50000+ rows. Starting single-pass stream to topic 'vitals_raw'.
Sent row 1/50000 | patient_id=abc123 | SpO2=95 | FiO2=40
Sent row 2/50000 | patient_id=def456 | SpO2=92 | FiO2=50
...
```

**Verification:**
- [ ] "Kafka Producer connected successfully"
- [ ] CSV loaded with 50000+ rows
- [ ] Rows streaming with patient IDs and vitals
- [ ] No error messages

**Troubleshooting:**
- "Connection refused": Kafka not ready, wait longer
- "File not found": Wrong directory, use absolute path
- "Module not found": Run `pip install kafka-python pandas`

---

### Step 3: Start Processing Consumer

**Terminal 2:**
```bash
cd src/data_pl
python processing_consumer.py
```

**Expected Output:**
```
Kafka Consumer connected. Listening to 'vitals_raw'.
Kafka Producer connected (for publishing enriched data).
Starting processing loop...
Processed: patient abc123 | FiO2_frac=0.4 | SF_ratio=237.5 | MAP_combined=85
Processed: patient def456 | FiO2_frac=0.5 | SF_ratio=184.0 | MAP_combined=78
...
```

**Verification:**
- [ ] Consumer connected to 'vitals_raw'
- [ ] Producer connected
- [ ] Processing messages with derived fields
- [ ] FiO2_frac, SF_ratio, MAP_combined calculated

**Troubleshooting:**
- No messages: Producer not running or Kafka issue
- Calculation errors: Check data format in CSV
- "Group rebalancing": Normal, wait a few seconds

---

### Step 4: Start ML Consumer

**Terminal 3:**
```bash
cd src/data_pl
python ml_consumer.py
```

**Expected Output:**
```
Loading model for ARDS from ../models/ards_rf_model.pkl ...
Loading model for Hypercapnic_RF from ../models/hypercapnia_rf_model.pkl ...
Loading model for Asthma_COPD from ../models/asthma_copd_rf_model.pkl ...
Loading model for PE_like from ../models/pe_like_rf_model.pkl ...
Loading model for Shock_like from ../models/shock_like_rf_model.pkl ...
All disease models loaded: ['ARDS', 'Hypercapnic_RF', 'Asthma_COPD', 'PE_like', 'Shock_like']
ML Consumer connected. Listening to 'vitals_enriched'.
ML Producer connected.
Starting ML multi-disease processing loop...
Patient abc123: HIGH RISK for ARDS (Prob: 0.72)
Patient abc123: Low risk for Hypercapnic_RF (Prob: 0.28)
...
```

**Verification:**
- [ ] All 5 models loaded successfully
- [ ] Consumer connected to 'vitals_enriched'
- [ ] Processing messages with risk predictions
- [ ] Both high and low risk alerts shown

**Troubleshooting:**
- "Model file not found": Check `src/models/` directory
- "Feature X not found": Processing consumer not running
- Import errors: `pip install scikit-learn shap joblib`

---

### Step 5: Start Agent Consumer (AI Recommendations)

**Terminal 4:**
```bash
cd src/data_pl

# Set API key in THIS terminal
set GOOGLE_API_KEY=your_actual_api_key_here    # Windows CMD
$env:GOOGLE_API_KEY="your_actual_api_key_here" # PowerShell

python agent_consumer.py
```

**Expected Output:**
```
Google Gemini model configured successfully.
Agent Consumer connected. Listening to 'alerts_explained'.
Agent Producer connected.
Starting Agent processing loop...
Agent processing primary alert for Patient abc123: ARDS (Prob: 0.72)
Sent to dashboard | Patient abc123 | Status=Concerning | Trend=worsening | 
Recommendation: Increase FiO₂ to 60%, assess PEEP requirements, obtain chest X-ray.
...
```

**Verification:**
- [ ] Gemini model configured successfully
- [ ] Consumer connected to 'alerts_explained'
- [ ] Processing alerts with AI recommendations
- [ ] Status classifications (Stable/Concerning/Critical)
- [ ] Trend analysis (worsening/stable/improving)

**Troubleshooting:**
- "API key not set": Set GOOGLE_API_KEY in THIS terminal
- "API key invalid": Check your key at makersuite.google.com
- Rate limiting: Normal, Gemini will retry
- "No alerts": ML Consumer not sending high-risk alerts

---

### Step 6: Start Dashboard Server

**Terminal 5:**
```bash
cd src/dashboard
python dashboard_server.py
```

**Expected Output:**
```
INFO:__main__:Dashboard Kafka Consumer connected to 'dashboard_recommendations'
INFO:aiohttp.access:Starting ICU Dashboard Server on http://0.0.0.0:8081
INFO:aiohttp.access:Consuming from Kafka topic: dashboard_recommendations
======== Running on http://0.0.0.0:8081 ========
(Press CTRL+C to quit)
```

**Verification:**
- [ ] Kafka consumer connected to 'dashboard_recommendations'
- [ ] Server running on port 8081
- [ ] No errors in console

**Troubleshooting:**
- Port 8081 in use: `netstat -ano | findstr :8081` (find and kill process)
- Module errors: `pip install aiohttp aiohttp-cors`
- "dashboard.html not found": Check file exists in src/dashboard/

---

## 🌐 Browser Testing

### Open Dashboard
1. Open Chrome/Edge browser
2. Navigate to: **http://localhost:8081**
3. Wait 5-10 seconds for initial connection

### Expected Behavior:

#### Header
- [ ] "ICU Patient Monitoring Command Center" title visible
- [ ] Connection status shows "Connected" with green dot
- [ ] Patient count shows (e.g., "5 Patients")
- [ ] Current time updating every second

#### Left Panel (Patient List)
- [ ] Multiple patient cards appearing
- [ ] Each card shows:
  - Patient ID (first 12 chars)
  - Status badge (Stable/Concerning/Critical)
  - 6 vital signs (HR, SpO₂, MAP, RR, FiO₂, ETCO₂)
  - Primary disease alert with probability
  - Trend arrow (↗/→/↘)
- [ ] Cards color-coded by severity
- [ ] Can scroll if many patients

#### Center Panel (Charts) - After Selecting Patient
1. **Click on any patient card**
2. Verify 4 charts appear:
   - [ ] Heart Rate (HR) - Red line chart
   - [ ] Oxygenation (SpO₂ & FiO₂) - Blue & purple dual line
   - [ ] Ventilation (ETCO₂ & RR) - Green & orange dual axis
   - [ ] Hemodynamics (MAP & S/F) - Pink & cyan dual axis
3. Charts should:
   - [ ] Show time on X-axis
   - [ ] Show values on Y-axis with units
   - [ ] Have legends identifying each line
   - [ ] Update smoothly when new data arrives
   - [ ] Show tooltips on hover

#### Right Panel (Risk Analysis)
- [ ] Disease risk bar chart showing all 5 diseases
- [ ] Bars color-coded (red/orange/yellow by probability)
- [ ] SHAP feature importance chart (top 8 features)
- [ ] Positive (red) and negative (blue) bars
- [ ] Clinical recommendation in amber box
- [ ] Recommendation text actionable and concise

### Real-Time Update Test
1. Watch a patient card for 5-10 seconds
2. Verify:
   - [ ] Vital signs update periodically
   - [ ] Status badge may change
   - [ ] Trend arrow may change
3. If patient is selected:
   - [ ] Charts extend with new data points
   - [ ] Lines animate smoothly (not jumpy)
   - [ ] Right panel updates with new risks

### Browser Console Check
1. Press **F12** to open developer tools
2. Go to **Console** tab
3. Look for:
   - [ ] "WebSocket connected" message
   - [ ] No red error messages
   - [ ] Periodic update messages (optional logging)

---

## 🐛 Common Issues & Solutions

### Issue: "No patients showing up"
**Symptoms:** Dashboard loads but patient list says "Waiting for patient data..."

**Causes & Fixes:**
1. **Data pipeline not running**
   - Check all 5 services are running (Producer, Processing, ML, Agent, Dashboard)
   - Verify no errors in any terminal
   
2. **Kafka topic lag**
   - Wait 30-60 seconds for data to propagate through all stages
   - Producer → Processing → ML → Agent → Dashboard takes time
   
3. **No high-risk patients**
   - Agent only sends patients with alerts (probability ≥ threshold)
   - Wait for data stream to progress to high-risk cases
   - Check ML Consumer terminal for "HIGH RISK" messages

**Solution:**
```bash
# Restart pipeline from scratch
# Close all terminals, then restart in order with 5-second delays
```

---

### Issue: "Charts not rendering"
**Symptoms:** Patient selected but charts area is blank or shows spinner forever

**Causes & Fixes:**
1. **JavaScript error**
   - Open browser console (F12)
   - Look for red errors
   - Common: Chart.js CDN not loaded (check internet)
   
2. **No history data**
   - Dashboard needs 2+ data points to draw charts
   - Wait 10-20 seconds after selecting patient
   
3. **Browser compatibility**
   - Use Chrome, Edge, or Firefox
   - Ensure JavaScript enabled
   - Disable ad blockers (may block Chart.js CDN)

**Solution:**
```javascript
// Test Chart.js loaded (in browser console)
console.log(typeof Chart);
// Should output: "function"
```

---

### Issue: "WebSocket keeps disconnecting"
**Symptoms:** Red "Disconnected" status, reconnection toast appears

**Causes & Fixes:**
1. **Dashboard server crashed**
   - Check Terminal 5 for Python errors
   - Restart dashboard server
   
2. **Network issue**
   - Firewall blocking WebSocket
   - Try: http://127.0.0.1:8081 instead of localhost
   
3. **Too many browser tabs**
   - Close unnecessary tabs
   - Dashboard creates one WebSocket per tab

**Solution:**
```bash
# Restart dashboard server
cd src/dashboard
python dashboard_server.py
```

---

### Issue: "Gemini API errors in Agent Consumer"
**Symptoms:** Agent Consumer shows "Error generating recommendation" or rate limit errors

**Causes & Fixes:**
1. **API key invalid**
   - Verify key at: https://makersuite.google.com/app/apikey
   - Ensure no extra spaces when setting env var
   
2. **Rate limiting**
   - Free tier: 15 requests/minute
   - Data streaming too fast
   - Solution: Increase sleep_seconds in Producer to 0.1 (slower)
   
3. **Model name typo**
   - Check agent_consumer.py line 26: `gemini-2.5-flash`
   - Update if different model name needed

**Solution:**
```bash
# Test API key (in Python)
import os
import google.generativeai as genai
genai.configure(api_key=os.environ['GOOGLE_API_KEY'])
model = genai.GenerativeModel('gemini-2.5-flash')
print("API key valid!")
```

---

### Issue: "Kafka connection refused"
**Symptoms:** Consumers/Producers show "Error connecting to Kafka"

**Causes & Fixes:**
1. **Kafka not started**
   ```bash
   docker ps
   # Should show kafka and zookeeper containers
   ```
   
2. **Kafka not ready**
   - Wait 30-60 seconds after `docker-compose up`
   - Check logs: `docker logs src-kafka-1`
   
3. **Port conflict**
   ```bash
   netstat -ano | findstr :9092
   # Should show Docker process only
   ```

**Solution:**
```bash
# Restart Kafka cleanly
cd src
docker-compose down
docker-compose up -d
# Wait 60 seconds
```

---

## 📊 Performance Benchmarks

### Expected Metrics:

**Data Pipeline Throughput:**
- Producer: 20 messages/sec (50ms delay)
- Processing: <5ms latency
- ML Inference: 50-100ms per patient (5 models)
- Agent LLM: 1-3 seconds per recommendation
- Dashboard: <100ms to display update

**Browser Performance:**
- Initial load: <2 seconds
- Chart render: <500ms
- Memory usage: ~150-250 MB per tab
- CPU: <5% when idle, 10-15% when updating

**Kafka Metrics:**
- Topic lag: <100 messages normally
- Message size: ~2-5 KB per message
- Retention: 7 days default

---

## 🧪 Advanced Testing

### Test 1: Multi-Patient Concurrent Display
1. Let producer run for 2-3 minutes
2. Dashboard should show 5-15 different patients
3. Click through several patients
4. All should have unique, updating charts

### Test 2: Stress Test (Optional)
1. Reduce producer sleep to 0.01 (100 msg/sec)
2. Monitor CPU and memory
3. Dashboard should handle gracefully
4. May see increased lag but no crashes

### Test 3: Disconnect/Reconnect
1. Stop dashboard server (CTRL+C)
2. Browser should show "Disconnected"
3. Restart server
4. Browser should auto-reconnect in 3 seconds

### Test 4: End-to-End Latency
1. Note timestamp in Producer output
2. Wait for same patient ID in Dashboard
3. Calculate time difference
4. Expected: 3-10 seconds (depends on LLM)

---

## 📝 Success Criteria

Your dashboard is working correctly if:

- ✅ All 6 services running without errors
- ✅ Dashboard shows multiple patients
- ✅ Patient cards update every few seconds
- ✅ Clicking patient shows 4 detailed charts
- ✅ Charts have data and animate smoothly
- ✅ Right panel shows disease risks and SHAP
- ✅ Recommendations appear and are readable
- ✅ Connection status shows green "Connected"
- ✅ No red errors in browser console
- ✅ System runs for 10+ minutes stably

---

## 🎓 Next Steps After Testing

Once everything works:

1. **Explore the data:**
   - Click through different patients
   - Observe how risks change over time
   - Note which features contribute most to each disease

2. **Customize the system:**
   - Adjust thresholds in `ml_consumer.py`
   - Modify prompt in `agent_consumer.py`
   - Add more charts in `dashboard.html`

3. **Learn the patterns:**
   - What makes a patient "Critical"?
   - How do trends correlate with outcomes?
   - Which features are most predictive?

4. **Present your project:**
   - Take screenshots of dashboard
   - Record a demo video
   - Document your findings

---

## 📞 Getting Help

If issues persist:

1. **Check all terminal outputs** for error messages
2. **Browser console** (F12) for JavaScript errors
3. **Docker logs**: `docker logs src-kafka-1`
4. **Verify dependencies**: `pip list | grep kafka`
5. **Restart everything** in order

**Common "nuclear option" fix:**
```bash
# Stop everything
# Close all terminals
# Run in order:
docker-compose down
docker-compose up -d
# Wait 60 seconds
# Start Python services one by one with 5-second gaps
```

---

**Testing Version:** 1.0  
**Last Updated:** Nov 2025  
**Status:** Ready for Production Testing 🚀

