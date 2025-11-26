# dashboard_server.py
"""
Real-time ICU Dashboard Server
Consumes from 'dashboard_recommendations' Kafka topic and serves data via WebSocket
"""

import json
import asyncio
import logging
from collections import defaultdict, deque
from datetime import datetime
from kafka import KafkaConsumer
from aiohttp import web, WSMsgType
import aiohttp_cors

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Store patient history in memory (time-series data)
# patient_history[patient_id] = deque([{"timestamp": ..., "data": {...}}, ...])
PATIENT_HISTORY = defaultdict(lambda: deque(maxlen=100))  # Keep last 100 readings per patient
ACTIVE_PATIENTS = {}  # Current state of each patient
WEBSOCKET_CLIENTS = set()


def kafka_consumer_thread(broker_url, topic_name, loop):
    """
    Kafka consumer that reads from dashboard_recommendations topic
    and updates in-memory patient state.
    """
    try:
        consumer = KafkaConsumer(
            topic_name,
            bootstrap_servers=[broker_url],
            auto_offset_reset="latest",  # Only new messages for dashboard
            enable_auto_commit=True,
            group_id="dashboard-viewer-group",
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )
        logger.info(f"Dashboard Kafka Consumer connected to '{topic_name}'")

        for message in consumer:
            data = message.value
            patient_data = data.get("patient_data", {})
            patient_id = patient_data.get("patient_id", "Unknown")

            # Add timestamp with milliseconds for better granularity
            timestamp = datetime.now().isoformat()
            data["timestamp"] = timestamp

            # Update active patients
            ACTIVE_PATIENTS[patient_id] = data

            # Add to history
            PATIENT_HISTORY[patient_id].append({
                "timestamp": timestamp,
                "data": data
            })

            logger.info(f"Received update for patient {patient_id}, broadcasting to {len(WEBSOCKET_CLIENTS)} clients")

            # Notify all connected WebSocket clients
            asyncio.run_coroutine_threadsafe(
                broadcast_update(patient_id),
                loop
            )

    except Exception as e:
        logger.error(f"Kafka consumer error: {e}")


async def broadcast_update(patient_id):
    """Broadcast update to all connected WebSocket clients."""
    if not WEBSOCKET_CLIENTS:
        logger.warning(f"No WebSocket clients connected, skipping broadcast for patient {patient_id}")
        return

    patient_data = ACTIVE_PATIENTS.get(patient_id)
    if not patient_data:
        logger.warning(f"No data found for patient {patient_id}")
        return

    message = json.dumps({
        "type": "patient_update",
        "patient_id": patient_id,
        "data": patient_data
    })

    # Send to all connected clients
    dead_clients = set()
    success_count = 0
    for ws in WEBSOCKET_CLIENTS:
        try:
            await ws.send_str(message)
            success_count += 1
        except Exception as e:
            logger.error(f"Error sending to WebSocket client: {e}")
            dead_clients.add(ws)

    # Clean up dead connections
    WEBSOCKET_CLIENTS.difference_update(dead_clients)
    logger.info(f"Broadcasted update for patient {patient_id} to {success_count} clients")


async def websocket_handler(request):
    """WebSocket endpoint for real-time updates."""
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    WEBSOCKET_CLIENTS.add(ws)

    logger.info(f"New WebSocket client connected. Total clients: {len(WEBSOCKET_CLIENTS)}")

    # Send initial state
    try:
        initial_data = {
            "type": "initial_state",
            "patients": ACTIVE_PATIENTS,
            "history": {pid: list(hist) for pid, hist in PATIENT_HISTORY.items()}
        }
        await ws.send_str(json.dumps(initial_data))

        # Keep connection alive and handle incoming messages
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                if msg.data == "ping":
                    await ws.send_str("pong")
            elif msg.type == WSMsgType.ERROR:
                logger.error(f"WebSocket error: {ws.exception()}")

    except Exception as e:
        logger.error(f"WebSocket handler error: {e}")
    finally:
        WEBSOCKET_CLIENTS.discard(ws)
        logger.info(f"WebSocket client disconnected. Total clients: {len(WEBSOCKET_CLIENTS)}")

    return ws


async def get_patients(request):
    """REST endpoint to get all active patients."""
    return web.json_response(list(ACTIVE_PATIENTS.values()))


async def get_patient_history(request):
    """REST endpoint to get patient history."""
    patient_id = request.match_info.get("patient_id")
    history = list(PATIENT_HISTORY.get(patient_id, []))
    return web.json_response(history)


async def index(request):
    """Serve the dashboard HTML."""
    import os
    dashboard_path = os.path.join(os.path.dirname(__file__), "dashboard.html")
    with open(dashboard_path, "r", encoding="utf-8") as f:
        return web.Response(text=f.read(), content_type="text/html")


def start_kafka_consumer_in_thread(broker_url, topic_name, loop):
    """Start Kafka consumer in a separate thread."""
    import threading
    thread = threading.Thread(
        target=kafka_consumer_thread,
        args=(broker_url, topic_name, loop),
        daemon=True
    )
    thread.start()


async def start_background_tasks(app):
    """Start background tasks when the app starts."""
    # Get the event loop and pass to Kafka consumer
    loop = asyncio.get_event_loop()
    broker_url = app['kafka_broker']
    topic_name = app['kafka_topic']
    start_kafka_consumer_in_thread(broker_url, topic_name, loop)


async def cleanup_background_tasks(app):
    """Cleanup background tasks when the app stops."""
    pass


def create_app(kafka_broker, kafka_topic):
    """Create and configure the aiohttp application."""
    app = web.Application()
    
    # Store Kafka config for background tasks
    app['kafka_broker'] = kafka_broker
    app['kafka_topic'] = kafka_topic

    # Configure CORS
    cors = aiohttp_cors.setup(app, defaults={
        "*": aiohttp_cors.ResourceOptions(
            allow_credentials=True,
            expose_headers="*",
            allow_headers="*"
        )
    })

    # Add routes
    app.router.add_get("/", index)
    app.router.add_get("/ws", websocket_handler)
    app.router.add_get("/api/patients", get_patients)
    app.router.add_get("/api/patients/{patient_id}/history", get_patient_history)

    # Configure CORS on all routes
    for route in list(app.router.routes()):
        cors.add(route)

    # Kafka consumer will be started in start_background_tasks
    app.on_startup.append(start_background_tasks)
    app.on_cleanup.append(cleanup_background_tasks)

    return app


if __name__ == "__main__":
    KAFKA_BROKER = "localhost:9092"
    KAFKA_TOPIC = "dashboard_recommendations"
    HOST = "0.0.0.0"
    PORT = 8081

    app = create_app(KAFKA_BROKER, KAFKA_TOPIC)

    logger.info(f"Starting ICU Dashboard Server on http://{HOST}:{PORT}")
    logger.info(f"Consuming from Kafka topic: {KAFKA_TOPIC}")

    web.run_app(app, host=HOST, port=PORT)

