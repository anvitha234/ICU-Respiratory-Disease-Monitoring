## ICU Patient Monitoring Dashboard

A real-time, AI-powered ICU patient monitoring system with multi-disease prediction and clinical recommendations.

### Prerequisites

1. **Docker Desktop** - Ensure Docker Desktop is installed and running
2. **Python 3.9+** - Required for all services
3. **Google API Key** - For Gemini AI recommendations

### Setup Instructions

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start Kafka infrastructure:**
   ```bash
   cd src
   docker-compose up -d
   ```
   This will start Kafka and Zookeeper containers.

3. **Set your Google API key:**
   ```bash
   # Windows Command Prompt
   set GOOGLE_API_KEY=YOUR_API_KEY_HERE
   
   # Windows PowerShell
   $env:GOOGLE_API_KEY="YOUR_API_KEY_HERE"
   
   # Linux/Mac
   export GOOGLE_API_KEY=YOUR_API_KEY_HERE
   ```

### Running the System

Open **5 separate terminals** and run the following components in order:

1. **Terminal 1 - Data Producer:**
   ```bash
   cd src/data_pl
   python dynamic_patient_producer.py
   ```

2. **Terminal 2 - Processing Consumer:**
   ```bash
   cd src/data_pl
   python processing_consumer.py
   ```

3. **Terminal 3 - ML Consumer:**
   ```bash
   cd src/data_pl
   python ml_consumer.py
   ```

4. **Terminal 4 - Agent Consumer:**
   ```bash
   cd src/data_pl
   set GOOGLE_API_KEY=YOUR_API_KEY_HERE  # Set API key in this terminal
   python agent_consumer.py
   ```

5. **Terminal 5 - Dashboard Server:**
   ```bash
   cd src/dashboard
   python dashboard_server.py
   ```

### Accessing the Dashboard

Once all services are running, open your browser and navigate to:
```
http://localhost:8081
```

The dashboard will automatically connect via WebSocket and display real-time patient data with:
- Patient list with vital signs
- Time-series charts (HR, SpO₂/FiO₂, ETCO₂/RR, MAP/S/F Ratio)
- Disease risk probabilities
- SHAP feature importance analysis
- AI-powered clinical recommendations

### Data Pipeline Flow

```
Raw Vitals → Feature Engineering → ML Predictions → AI Recommendations → Dashboard
    ↓              ↓                      ↓                ↓                  ↓
Producer    Processing           ML Consumer      Agent Consumer    WebSocket UI
            Consumer             (5 Models)       (Gemini AI)
```
