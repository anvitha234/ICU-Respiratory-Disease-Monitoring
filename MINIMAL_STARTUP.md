# Minimal Steps to Run Dashboard

## Prerequisites
- Docker Desktop installed and running
- Python 3.9+ installed
- Google API Key ([Get one here](https://makersuite.google.com/app/apikey))

## Steps

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Set Google API Key (Windows CMD)
```bash
set GOOGLE_API_KEY=your_actual_api_key_here
```

### 3. Start Kafka (Terminal 1)
```bash
cd src
docker-compose up
```
Wait 30 seconds for Kafka to initialize.

### 4. Start Data Producer (Terminal 2)
```bash
cd src/data_pl
python dynamic_patient_producer.py
```

### 5. Start Processing Consumer (Terminal 3)
```bash
cd src/data_pl
python processing_consumer.py
```

### 6. Start ML Consumer (Terminal 4)
```bash
cd src/data_pl
python ml_consumer.py
```

### 7. Start Agent Consumer (Terminal 5)
```bash
cd src/data_pl
set GOOGLE_API_KEY=your_api_key_here
python agent_consumer.py
```

### 8. Start Dashboard Server (Terminal 6)
```bash
cd src/dashboard
python dashboard_server.py
```

### 9. Open Dashboard
Wait 10-15 seconds, then open: **http://localhost:8081**

---

## Quick Alternative (Windows)
If you prefer a single command:
```bash
set GOOGLE_API_KEY=your_api_key_here
start_dashboard.bat
```

