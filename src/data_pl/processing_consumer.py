# processing_consumer.py
import json
from kafka import KafkaConsumer, KafkaProducer
import sys

def create_kafka_consumer(broker_url, input_topic):
    """Creates and returns a KafkaConsumer instance."""
    try:
        consumer = KafkaConsumer(
            input_topic,
            bootstrap_servers=[broker_url],
            auto_offset_reset='earliest',
            enable_auto_commit=False,
            # group_id='vitals-processor-group',
            value_deserializer=lambda v: json.loads(v.decode('utf-8'))
        )
        print(f"Kafka Consumer connected. Listening to '{input_topic}'.")
        return consumer
    except Exception as e:
        print(f"Error connecting consumer: {e}")
        sys.exit(1)

def create_kafka_producer(broker_url):
    """Creates and returns a KafkaProducer instance."""
    try:
        producer = KafkaProducer(
            bootstrap_servers=[broker_url],
            value_serializer=lambda v: json.dumps(v).encode('utf-8')
        )
        print("Kafka Producer connected (for publishing enriched data).")
        return producer
    except Exception as e:
        print(f"Error connecting producer: {e}")
        sys.exit(1)

def calculate_derived_fields(data):
    """
    Calculates derived features needed by the disease models:
      - FiO2_frac = FiO2 (%) / 100
      - SF_ratio = SpO2 / FiO2_frac (SpO2/FiO2 ratio)
      - MAP_combined = Prefers ART_MBP if available, else NIBP_MBP
    """
    try:
        # Calculate FiO2_frac
        fio2_perc = float(data.get("Solar8000/FIO2", 0.0))
        spo2 = float(data.get("Solar8000/PLETH_SPO2", 0.0))

        fio2_frac = round(fio2_perc / 100.0, 4) if fio2_perc > 0 else 0.0
        data["FIO2_frac"] = fio2_frac

        # Calculate SF_ratio
        if fio2_frac > 0:
            data["SF_ratio"] = round(spo2 / fio2_frac, 2)
        else:
            data["SF_ratio"] = None

        # Calculate MAP_combined (prefer arterial line over non-invasive)
        art_mbp = data.get("Solar8000/ART_MBP")
        nibp_mbp = data.get("Solar8000/NIBP_MBP")
        
        if art_mbp is not None and art_mbp > 0:
            data["MAP_combined"] = float(art_mbp)
        elif nibp_mbp is not None and nibp_mbp > 0:
            data["MAP_combined"] = float(nibp_mbp)
        else:
            data["MAP_combined"] = None

    except Exception as e:
        print(f"Warning: Error in deriving fields: {e}")

    return data

def process_messages(consumer, producer, output_topic):
    """The main processing loop. Consumes, calculates, and produces."""
    print("Starting processing loop...")
    try:
        for message in consumer:
            enriched_data = calculate_derived_fields(message.value)

            producer.send(output_topic, value=enriched_data)

            print(
                f"Processed: patient {enriched_data.get('patient_id')} | "
                f"FiO2_frac={enriched_data.get('FIO2_frac')} | "
                f"SF_ratio={enriched_data.get('SF_ratio')} | "
                f"MAP_combined={enriched_data.get('MAP_combined')}"
            )

    except KeyboardInterrupt:
        print("\nStopping processing.")
    finally:
        consumer.close()
        producer.flush()
        producer.close()
        print("Consumer and Producer closed.")

if __name__ == "__main__":
    KAFKA_BROKER = "localhost:9092"
    INPUT_TOPIC = "vitals_raw"
    OUTPUT_TOPIC = "vitals_enriched"

    kafka_consumer = create_kafka_consumer(KAFKA_BROKER, INPUT_TOPIC)
    kafka_producer = create_kafka_producer(KAFKA_BROKER)

    if kafka_consumer and kafka_producer:
        process_messages(kafka_consumer, kafka_producer, OUTPUT_TOPIC)
