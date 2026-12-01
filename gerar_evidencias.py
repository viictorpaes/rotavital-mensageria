"""
Executa automaticamente os experimentos reais do Caminho A (ElasticMQ local)
e gera os logs (.txt) e os prints de terminal (.png) na pasta evidencias/,
no mesmo padrão visual do repositório rotavital-serverless.

Como rodar no seu terminal (fora do proxy do sandbox):
    python gerar_evidencias.py
"""
import os
import shutil
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import boto3
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
EVID_DIR = BASE_DIR / "evidencias"
ENDPOINT = "http://localhost:9324"
QUEUE_URL = f"{ENDPOINT}/000000000000/guias"
DLQ_URL = f"{ENDPOINT}/000000000000/guias-dlq"


def aws_cmd_prefix():
    aws_v2 = Path("C:/Program Files/Amazon/AWSCLIV2/aws.exe")
    if aws_v2.exists():
        return [str(aws_v2)]
    return [sys.executable, "-m", "awscli"]


def base_env():
    env = os.environ.copy()
    env["AWS_ACCESS_KEY_ID"] = "x"
    env["AWS_SECRET_ACCESS_KEY"] = "x"
    env["AWS_DEFAULT_REGION"] = "us-east-1"
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_capture(cmd, env=None):
    proc = subprocess.run(
        cmd,
        cwd=BASE_DIR,
        env=env or base_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()


def stream_process(proc, prefix=""):
    lines = []

    def _reader():
        for raw in proc.stdout:
            ts = time.strftime("%H:%M:%S")
            line = f"[{ts}] {prefix}{raw.rstrip()}"
            print("  ", line, flush=True)
            lines.append(line)

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    return lines, t


def render_png(title: str, txt_path: Path, png_path: Path):
    raw = txt_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    wrapped = []
    for line in raw.split("\n"):
        if not line:
            wrapped.append("")
        else:
            wrapped.extend(textwrap.wrap(line, width=108, replace_whitespace=False) or [""])

    font = ImageFont.load_default()
    title_font = font
    for candidate in ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf"):
        if Path(candidate).exists():
            font = ImageFont.truetype(candidate, 14)
            break
    for candidate in ("C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/courbd.ttf"):
        if Path(candidate).exists():
            title_font = ImageFont.truetype(candidate, 15)
            break

    pad_x = 24
    header_h = 44
    line_h = 20
    width = 1120
    height = max(240, header_h + 32 + len(wrapped) * line_h + 24)

    img = Image.new("RGB", (width, height), (13, 17, 23))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(0, 0), (width, header_h)], fill=(22, 27, 34))
    draw.line([(0, header_h), (width, header_h)], fill=(48, 54, 61), width=1)
    draw.text((pad_x, 13), title, font=title_font, fill=(88, 166, 255))

    y = header_h + 18
    for line in wrapped:
        color = (230, 237, 243)
        if line.startswith("=== ") or line.startswith("$ "):
            color = (126, 231, 135)
        elif "falhou; volta para a fila:" in line:
            color = (255, 166, 87)
        draw.text((pad_x, y), line, font=font, fill=color)
        y += line_h

    png_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(png_path, "PNG")


def reset_queues(sqs):
    for q in (QUEUE_URL, DLQ_URL):
        try:
            sqs.delete_queue(QueueUrl=q)
        except Exception:
            pass


def ensure_elasticmq():
    _, ps_out = run_capture(
        ["docker", "ps", "--filter", "publish=9324", "--format", "{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"]
    )
    if not ps_out:
        print("Subindo container softwaremill/elasticmq-native na porta 9324...")
        run_capture(
            ["docker", "run", "-d", "--rm", "--name", "elasticmq-rotavital", "-p", "9324:9324", "softwaremill/elasticmq-native"]
        )
        time.sleep(3)
        _, ps_out = run_capture(
            ["docker", "ps", "--filter", "publish=9324", "--format", "{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"]
        )
    return ps_out


def main():
    EVID_DIR.mkdir(parents=True, exist_ok=True)
    sqs = boto3.client(
        "sqs",
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="x",
        aws_secret_access_key="x",
    )
    aws = aws_cmd_prefix()

    print("1/4 Executando Passo 2 (ElasticMQ + create-queue guias com VisibilityTimeout=15)...")
    ps_out = ensure_elasticmq()
    reset_queues(sqs)
    _, out_create = run_capture(
        aws + ["sqs", "create-queue", "--queue-name", "guias", "--attributes", "VisibilityTimeout=15", "--endpoint-url", ENDPOINT]
    )
    _, out_attrs = run_capture(
        aws + [
            "sqs", "get-queue-attributes",
            "--queue-url", QUEUE_URL,
            "--attribute-names", "VisibilityTimeout", "QueueArn",
            "--endpoint-url", ENDPOINT,
        ]
    )
    log1 = "\n".join([
        "=== PASSO 2: ELASTICMQ NO AR E CRIACAO DA FILA GUIAS ===",
        "$ docker ps --filter publish=9324",
        ps_out,
        "",
        "$ aws sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 --endpoint-url http://localhost:9324",
        out_create,
        "",
        "$ aws sqs get-queue-attributes --queue-url http://localhost:9324/000000000000/guias --attribute-names VisibilityTimeout QueueArn --endpoint-url http://localhost:9324",
        out_attrs,
    ])
    txt1 = EVID_DIR / "passo2_fila.txt"
    txt1.write_text(log1 + "\n", encoding="utf-8")
    render_png("Passo 2 - ElasticMQ local e criacao da fila guias (VisibilityTimeout=15)", txt1, EVID_DIR / "01-passo2-fila-elasticmq.png")

    print("2/4 Executando Passo 5.1 (1 consumidor + produtor + visibility timeout ~34 s)...")
    cons1 = subprocess.Popen(
        [sys.executable, "-u", "consumidor.py"],
        cwd=BASE_DIR,
        env=base_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    lines1, t1 = stream_process(cons1)
    time.sleep(1.0)
    _, out_prod1 = run_capture([sys.executable, "produtor.py"])
    time.sleep(34.0)
    cons1.terminate()
    try:
        cons1.wait(timeout=5)
    except subprocess.TimeoutExpired:
        cons1.kill()
    t1.join(timeout=2)

    log2 = "\n".join([
        "=== PASSO 5.1: UM CONSUMIDOR E VISIBILITY TIMEOUT (15 s) ===",
        "$ python produtor.py",
        out_prod1,
        "",
        "$ python consumidor.py",
        *lines1,
    ])
    txt2 = EVID_DIR / "passo5_um_consumidor.txt"
    txt2.write_text(log2 + "\n", encoding="utf-8")
    render_png("Passo 5.1 - 1 consumidor (20 guias + mensagem invalida voltando a cada 15 s)", txt2, EVID_DIR / "02-passo5-um-consumidor-visibility-timeout.png")

    print("3/4 Executando Passo 5.2 (2 consumidores em paralelo dividindo as mensagens ~20 s)...")
    reset_queues(sqs)
    sqs.create_queue(QueueName="guias", Attributes={"VisibilityTimeout": "15"})

    c_a = subprocess.Popen(
        [sys.executable, "-u", "consumidor.py"],
        cwd=BASE_DIR,
        env=base_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    c_b = subprocess.Popen(
        [sys.executable, "-u", "consumidor.py"],
        cwd=BASE_DIR,
        env=base_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    lines_a, ta = stream_process(c_a, prefix="[Terminal 1] ")
    lines_b, tb = stream_process(c_b, prefix="[Terminal 2] ")
    time.sleep(1.5)
    _, out_prod2 = run_capture([sys.executable, "produtor.py"])
    time.sleep(20.0)
    for p in (c_a, c_b):
        p.terminate()
    for p in (c_a, c_b):
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
    ta.join(timeout=2)
    tb.join(timeout=2)

    qtd_a = sum(1 for l in lines_a if "guia G-R-" in l)
    qtd_b = sum(1 for l in lines_b if "guia G-R-" in l)
    log3 = "\n".join([
        "=== PASSO 5.2: DOIS CONSUMIDORES EM PARALELO DIVIDINDO O TRABALHO ===",
        "$ python produtor.py",
        out_prod2,
        "",
        f"--- Resumo da divisao: Terminal 1 (PID {c_a.pid}) = {qtd_a} guias | Terminal 2 (PID {c_b.pid}) = {qtd_b} guias ---",
        "",
        f"$ python consumidor.py  # Terminal 1 (PID {c_a.pid})",
        *lines_a,
        "",
        f"$ python consumidor.py  # Terminal 2 (PID {c_b.pid})",
        *lines_b,
    ])
    txt3 = EVID_DIR / "passo5_dois_consumidores.txt"
    txt3.write_text(log3 + "\n", encoding="utf-8")
    render_png("Passo 5.2 - 2 consumidores dividindo as 20 mensagens + reentrega", txt3, EVID_DIR / "03-passo5-dois-consumidores.png")

    print("4/4 Executando Opcional DLQ (guias-dlq com maxReceiveCount=3 ~48 s)...")
    reset_queues(sqs)
    _, out_dlq_cfg = run_capture([sys.executable, "configurar_dlq.py"])
    c_dlq = subprocess.Popen(
        [sys.executable, "-u", "consumidor.py"],
        cwd=BASE_DIR,
        env=base_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    lines_dlq, t_dlq = stream_process(c_dlq)
    time.sleep(1.0)
    sqs.send_message(QueueUrl=QUEUE_URL, MessageBody='{"requisicaoId": "R-001", "hospital": "H-Recife"}')
    sqs.send_message(QueueUrl=QUEUE_URL, MessageBody='{"hospital": "H-Recife"}')
    time.sleep(48.0)
    c_dlq.terminate()
    try:
        c_dlq.wait(timeout=5)
    except subprocess.TimeoutExpired:
        c_dlq.kill()
    t_dlq.join(timeout=2)

    _, out_dlq_msg = run_capture(
        aws + [
            "sqs", "receive-message",
            "--queue-url", DLQ_URL,
            "--attribute-names", "All",
            "--endpoint-url", ENDPOINT,
        ]
    )
    log4 = "\n".join([
        "=== OPCIONAL: DEAD LETTER QUEUE (guias-dlq, maxReceiveCount=3) ===",
        "$ python configurar_dlq.py",
        out_dlq_cfg,
        "",
        "$ python consumidor.py  # 1 pedido valido + 1 invalido (3 falhas -> DLQ)",
        *lines_dlq,
        "",
        "$ aws sqs receive-message --queue-url http://localhost:9324/000000000000/guias-dlq --attribute-names All --endpoint-url http://localhost:9324",
        out_dlq_msg,
    ])
    txt4 = EVID_DIR / "passo5_opcional_dlq.txt"
    txt4.write_text(log4 + "\n", encoding="utf-8")
    render_png("Opcional - Dead Letter Queue (guias-dlq apos 3 tentativas)", txt4, EVID_DIR / "04-opcional-dlq.png")

    # Deixa a fila guias limpa e pronta para gravacao do video
    reset_queues(sqs)
    sqs.create_queue(QueueName="guias", Attributes={"VisibilityTimeout": "15"})
    print("\nConcluido! Evidencias geradas em:", EVID_DIR)


if __name__ == "__main__":
    main()
