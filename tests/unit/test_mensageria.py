import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock

import consumidor
import produtor


class TestMensageriaRotaVital(unittest.TestCase):
    def test_produtor_envia_20_validas_e_1_invalida(self):
        sqs = MagicMock()
        buf = io.StringIO()
        with redirect_stdout(buf):
            produtor.publicar_pedidos(sqs, "http://localhost:9324/000000000000/guias")

        self.assertEqual(sqs.send_message.call_count, 21)
        chamadas = sqs.send_message.call_args_list

        primeiro = json.loads(chamadas[0].kwargs["MessageBody"])
        vigessimo = json.loads(chamadas[19].kwargs["MessageBody"])
        invalido = json.loads(chamadas[20].kwargs["MessageBody"])

        self.assertEqual(primeiro, {"requisicaoId": "R-001", "hospital": "H-Recife"})
        self.assertEqual(vigessimo, {"requisicaoId": "R-020", "hospital": "H-Recife"})
        self.assertEqual(invalido, {"hospital": "H-Recife"})
        self.assertNotIn("requisicaoId", invalido)
        self.assertIn("21 mensagens enviadas", buf.getvalue())

    def test_consumidor_confirma_apenas_apos_processar_com_sucesso(self):
        sqs = MagicMock()
        sqs.receive_message.return_value = {
            "Messages": [
                {
                    "Body": json.dumps({"requisicaoId": "R-001", "hospital": "H-Recife"}),
                    "ReceiptHandle": "rh-valido-1",
                    "Attributes": {"ApproximateReceiveCount": "1"},
                }
            ]
        }

        buf = io.StringIO()
        with redirect_stdout(buf):
            consumidor.consumir_lote(sqs, "http://localhost:9324/000000000000/guias")

        self.assertIn("guia G-R-001 H-Recife", buf.getvalue())
        sqs.delete_message.assert_called_once_with(
            QueueUrl="http://localhost:9324/000000000000/guias",
            ReceiptHandle="rh-valido-1",
        )

    def test_consumidor_nao_apaga_mensagem_invalida_permitindo_reentrega(self):
        sqs = MagicMock()
        sqs.receive_message.return_value = {
            "Messages": [
                {
                    "Body": json.dumps({"hospital": "H-Recife"}),
                    "ReceiptHandle": "rh-invalido",
                    "Attributes": {"ApproximateReceiveCount": "2"},
                }
            ]
        }

        buf = io.StringIO()
        with redirect_stdout(buf):
            consumidor.consumir_lote(sqs, "http://localhost:9324/000000000000/guias")

        saida = buf.getvalue()
        self.assertIn("falhou; volta para a fila: mensagem sem requisicaoId", saida)
        self.assertIn("ApproximateReceiveCount", saida)
        sqs.delete_message.assert_not_called()


if __name__ == "__main__":
    unittest.main()
