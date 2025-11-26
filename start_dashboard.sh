#!/bin/bash

echo "========================================"
echo "ICU Dashboard Startup Helper"
echo "========================================"
echo ""

# Check if GOOGLE_API_KEY is set
if [ -z "$GOOGLE_API_KEY" ]; then
    echo "ERROR: GOOGLE_API_KEY environment variable is not set!"
    echo ""
    echo "Please set your Google API key first:"
    echo "   export GOOGLE_API_KEY=YOUR_API_KEY_HERE"
    echo ""
    exit 1
fi

echo "Step 1: Starting Kafka services..."
cd src
gnome-terminal --title="Kafka Services" -- bash -c "docker-compose up; exec bash" &
echo "Waiting for Kafka to initialize (30 seconds)..."
sleep 30
cd ..

echo ""
echo "Step 2: Starting Data Producer..."
gnome-terminal --title="Data Producer" -- bash -c "cd src/data_pl && python dynamic_patient_producer.py; exec bash" &

sleep 3

echo ""
echo "Step 3: Starting Processing Consumer..."
gnome-terminal --title="Processing Consumer" -- bash -c "cd src/data_pl && python processing_consumer.py; exec bash" &

sleep 3

echo ""
echo "Step 4: Starting ML Consumer..."
gnome-terminal --title="ML Consumer" -- bash -c "cd src/data_pl && python ml_consumer.py; exec bash" &

sleep 5

echo ""
echo "Step 5: Starting Agent Consumer..."
gnome-terminal --title="Agent Consumer" -- bash -c "cd src/data_pl && export GOOGLE_API_KEY=$GOOGLE_API_KEY && python agent_consumer.py; exec bash" &

sleep 3

echo ""
echo "Step 6: Starting Dashboard Server..."
gnome-terminal --title="Dashboard Server" -- bash -c "cd src/dashboard && python dashboard_server.py; exec bash" &

echo ""
echo "========================================"
echo "All services started!"
echo "========================================"
echo ""
echo "Dashboard will be available at: http://localhost:8081"
echo ""
echo "Wait 10-15 seconds for all services to connect, then open:"
echo "   http://localhost:8081"
echo ""

