"""
Script opcional (Passo 5 - Opcionais):
Cria a Dead Letter Queue (guias-dlq) e associa a RedrivePolicy (maxReceiveCount=3)
na fila principal (guias), para que mensagens inválidas saiam da fila após 3 tentativas.
"""
import json
import boto3

sqs = boto3.client(
    "sqs",
    endpoint_url="http://localhost:9324",
    region_name="us-east-1",
    aws_access_key_id="x",
    aws_secret_access_key="x",
)

dlq_url = sqs.create_queue(QueueName="guias-dlq")["QueueUrl"]
dlq_arn = sqs.get_queue_attributes(
    QueueUrl=dlq_url, AttributeNames=["QueueArn"]
)["Attributes"]["QueueArn"]

guias_url = sqs.create_queue(
    QueueName="guias",
    Attributes={
        "VisibilityTimeout": "15",
        "RedrivePolicy": json.dumps(
            {"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"}
        ),
    },
)["QueueUrl"]

print("DLQ criada:", dlq_url)
print("DLQ ARN:", dlq_arn)
print("Fila principal configurada com maxReceiveCount=3:", guias_url)
