import json
import os
import boto3


def criar_cliente_sqs():
    return boto3.client(
        "sqs",
        endpoint_url="http://localhost:9324",
        region_name="us-east-1",
        aws_access_key_id="x",
        aws_secret_access_key="x",
    )


def processar(pedido):
    if "requisicaoId" not in pedido:
        raise ValueError("mensagem sem requisicaoId")
    print(
        os.getpid(),
        "guia G-" + pedido["requisicaoId"],
        pedido.get("hospital"),
        flush=True,
    )


def consumir_lote(sqs, url):
    resp = sqs.receive_message(
        QueueUrl=url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=10,
        MessageSystemAttributeNames=["ApproximateReceiveCount"],
    )
    for m in resp.get("Messages", []):
        try:
            processar(json.loads(m["Body"]))
            sqs.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])
        except Exception as e:
            print("falhou; volta para a fila:", e, m.get("Attributes"), flush=True)


def main():
    sqs = criar_cliente_sqs()
    url = sqs.get_queue_url(QueueName="guias")["QueueUrl"]
    while True:
        consumir_lote(sqs, url)


if __name__ == "__main__":
    main()
