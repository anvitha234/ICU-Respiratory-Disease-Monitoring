# dynamic_patient_producer.py

import json
import time
from kafka import KafkaProducer
import pandas as pd
import os

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # ...\src\data_pl
SRC_DIR = os.path.dirname(BASE_DIR)                     # ...\src
DATA_PATH = os.path.join(SRC_DIR, "clean_lung_timeseries_3s_final.csv")


def create_kafka_producer(broker_url="localhost:9092"):
    """Creates and returns a KafkaProducer instance."""
    try:
        producer = KafkaProducer(
            bootstrap_servers=[broker_url],
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        print("Kafka Producer connected successfully.")
        return producer
    except Exception as e:
        print(f"Error connecting to Kafka: {e}")
        return None


def stream_data_from_csv(
    producer,
    topic_name,
    data_path=DATA_PATH,
    sleep_seconds=2.0,  # Slowed down for real-time dashboard visualization
):
    """
    Streams ICU lung timeseries data row-by-row from the CSV
    to the Kafka topic, ONE PASS ONLY (demo-friendly).
    """
    if producer is None:
        return

    print(f"Loading data from {data_path} ...")
    df = pd.read_csv(data_path)
    total_rows = len(df)
    print(f"Loaded {total_rows} rows. Starting single-pass stream to topic '{topic_name}'.")

    try:
        for idx, row in df.iterrows():
            payload = row.to_dict()

            # Ensure JSON serializable (convert numpy / timestamp types)
            for k, v in payload.items():
                if isinstance(v, pd.Timestamp):
                    payload[k] = v.isoformat()
                elif hasattr(v, "item"):
                    payload[k] = v.item()

            producer.send(topic_name, value=payload)
            print(
                f"Sent row {idx + 1}/{total_rows} | "
                f"patient_id={payload.get('patient_id')} | "
                f"SpO2={payload.get('Solar8000/PLETH_SPO2')} | "
                f"FiO2={payload.get('Solar8000/FIO2')}"
            )
            time.sleep(sleep_seconds)

        print("Finished streaming dataset once. Stopping producer.")

    except KeyboardInterrupt:
        print("\nStopping data generation (keyboard interrupt).")
    finally:
        producer.flush()
        producer.close()
        print("Kafka Producer closed.")


if __name__ == "__main__":
    KAFKA_BROKER = "localhost:9092"
    KAFKA_TOPIC = "vitals_raw"

    kafka_producer = create_kafka_producer(KAFKA_BROKER)

    if kafka_producer:
        stream_data_from_csv(kafka_producer, KAFKA_TOPIC)
