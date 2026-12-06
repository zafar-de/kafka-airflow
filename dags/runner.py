import json
import uuid
import requests
from datetime import datetime
from airflow.decorators import dag, task
from airflow.providers.apache.kafka.operators.produce import ProduceToTopicOperator

# Configuration
API_ENDPOINT = "https://api.weatherapi.com/v1/forecast.json?key=16bfde6375bc4f7f817185459260312"
KAFKA_TOPIC = "current_weather"
KAFKA_CONN_ID = "kafka_default"


def fetch_and_format_messages(api_url: str, query_params: dict):
    """
    Generator function required by ProduceToTopicOperator.
    Queries the API and yields (key, value) tuples for Kafka.
    """
    response = requests.get(api_url, params=query_params, timeout=15)
    response.raise_for_status()
    records = response.json()

    # Ensure records is a list even if the API returns a single dict
    if isinstance(records, dict):
        records = [records]

    for record in records:
        # Use an existing ID from the API payload or generate a UUID as the message key
        msg_key = str(record.get("id", uuid.uuid4())).encode("utf-8")
        msg_value = json.dumps(record).encode("utf-8")
        yield (msg_key, msg_value)


@dag(
    dag_id="api_to_kafka_producer",
    start_date=datetime(2026, 12, 6),
    schedule="@hourly",
    catchup=False,
    tags=["kafka", "ingestion", "api"],
)
def api_to_kafka_pipeline():

    @task
    def build_api_query() -> dict:
        """Dynamically construct query parameters (e.g., pagination or filters)."""
        city = input('Enter city name')
        return {"q": city.capitalize}

    query_params = build_api_query()

    produce_to_kafka = ProduceToTopicOperator(
        task_id="produce_api_data_to_kafka",
        kafka_config_id=KAFKA_CONN_ID,
        topic=KAFKA_TOPIC,
        producer_function=fetch_and_format_messages,
        producer_function_kwargs={
            "api_url": API_ENDPOINT,
            "query_params": query_params,
        },
        poll_timeout=30,
    )

    query_params >> produce_to_kafka


api_to_kafka_pipeline()
