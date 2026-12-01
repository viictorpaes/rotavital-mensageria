import json
import boto3


def criar_cliente_sqs():
    return boto3.client(
        "sqs",
        endpoint_url="http://localhost:9324",
        region_name="us-east-1",
        aws_access_key_id="x",
        aws_secret_access_key="x",
    )


def publicar_pedidos(sqs, url):
    for i in range(1, 21):
        pedido = {"requisicaoId": f"R-{i:03d}", "hospital": "H-Recife"}
        sqs.send_message(QueueUrl=url, MessageBody=json.dumps(pedido))
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps({"hospital": "H-Recife"}))
    print("21 mensagens enviadas")


def main():
    sqs = criar_cliente_sqs()
    url = sqs.get_queue_url(QueueName="guias")["QueueUrl"]
    publicar_pedidos(sqs, url)


if __name__ == "__main__":
    main()
