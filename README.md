# Rota Vital — Mensageria Assíncrona (`guias` com SQS / ElasticMQ)

Atividade Individual 2 (**Mensageria**) · Infraestrutura de Software · ADS · CESAR School · 2026.2

Este repositório implementa a comunicação assíncrona com fila compatível com o **Amazon SQS** para emissão das guias de transporte (`G-R-xxx`) de requisições hospitalares do [Rotavital](https://github.com/viictorpaes/Rotavital), exercitando na prática:
1. Confirmação explícita pós-processamento (`delete_message`);
2. Divisão de trabalho entre múltiplos consumidores concorrentes (*competing consumers*);
3. Entrega **pelo menos uma vez** (*at-least-once delivery*) e ordenação de melhor esforço em filas padrão;
4. Retorno automático de mensagens com falha após o *visibility timeout* (`15 s`) e isolamento opcional com **Dead Letter Queue (DLQ)**.

---

## Caminho escolhido

**Caminho A (recomendado): ElasticMQ local em Docker**

- **Sistema operacional**: Windows 11 (Docker Desktop + WSL2 / Git Bash / PowerShell)
- **Fila compatível com SQS**: `softwaremill/elasticmq-native` (`http://localhost:9324`)
- **Linguagem / SDK**: Python `3.12` + `boto3` (`requirements.txt`) + AWS CLI

---

## Estrutura do projeto

```text
rotavital-mensageria/
├── evidencias/
│   ├── 01-passo2-fila-elasticmq.png
│   ├── 02-passo5-um-consumidor-visibility-timeout.png
│   ├── 03-passo5-dois-consumidores.png
│   ├── 04-opcional-dlq.png
│   ├── passo2_fila.txt
│   ├── passo5_um_consumidor.txt
│   ├── passo5_dois_consumidores.txt
│   └── passo5_opcional_dlq.txt
├── tests/
│   └── unit/
│       └── test_mensageria.py # Testes unitários do produtor e do consumidor
├── configurar_dlq.py          # (Opcional) Cria guias-dlq e RedrivePolicy (maxReceiveCount=3)
├── consumidor.py              # Passo 3: consumidor SQS com confirmação pós-processamento
├── gerar_evidencias.py        # Automação da coleta de logs (.txt) e prints (.png)
├── preparar_fila.ps1          # Helper PowerShell para (re)criar a fila guias (VisibilityTimeout=15)
├── produtor.py                # Passo 4: publica 20 pedidos válidos (R-001..R-020) e 1 inválido
├── requirements.txt           # Dependência boto3
└── README.md
```

---

## Como rodar (reproduzível)

### Passo 1. Pré-requisitos e dependências

Com Docker Desktop em execução, Python 3.12 e AWS CLI instalados:

```bash
pip install -r requirements.txt
```

### Passo 2. Subir o ElasticMQ e criar a fila `guias`

No **Terminal 1**, deixe o ElasticMQ rodando na porta `9324`:

```bash
docker run --rm -p 9324:9324 softwaremill/elasticmq-native
```

No **Terminal 2**, configure credenciais fictícias e crie a fila `guias` com `VisibilityTimeout=15`:

**No Git Bash / WSL:**
```bash
export AWS_ACCESS_KEY_ID=x AWS_SECRET_ACCESS_KEY=x AWS_DEFAULT_REGION=us-east-1
aws sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 \
  --endpoint-url http://localhost:9324
```

**No PowerShell (alternativa direta):**
```powershell
.\preparar_fila.ps1
```

### Passo 3 e 4. Executar com 1 consumidor (Passo 5.1)

1. Em um terminal, inicie um consumidor:
   ```bash
   python consumidor.py
   ```
2. Em outro terminal, publique as 21 mensagens (20 válidas `R-001` a `R-020` + 1 inválida sem `requisicaoId`):
   ```bash
   python produtor.py
   ```
3. Observe que as 20 guias (`guia G-R-001` até `guia G-R-020`) são processadas e removidas da fila, enquanto a mensagem inválida falha e **reaparece a cada ~15 segundos** com `ApproximateReceiveCount` incrementando (`'1'`, `'2'`, `'3'`, ...).

### Passo 5.2. Executar com 2 consumidores dividindo o trabalho

1. Interrompa o consumidor anterior (`Ctrl+C`) e recrie/limpe a fila para remover a mensagem inválida antiga:
   ```bash
   # Git Bash / WSL
   aws sqs purge-queue --queue-url http://localhost:9324/000000000000/guias --endpoint-url http://localhost:9324
   # Ou no PowerShell: .\preparar_fila.ps1
   ```
2. Abra **dois terminais separados**, rodando em cada um:
   ```bash
   python consumidor.py
   ```
   *(Cada terminal exibirá um `PID` diferente no início de cada linha).*
3. Em um terceiro terminal, execute novamente:
   ```bash
   python produtor.py
   ```
4. Observe a divisão das 20 mensagens válidas entre os dois `PID`s e o retorno periódico da mensagem inválida após o *visibility timeout* de 15 segundos (podendo cair em qualquer um dos dois consumidores a cada tentativa).

### Opcional: Dead Letter Queue (`guias-dlq` com `maxReceiveCount=3`)

Para configurar uma fila de mensagens mortas que retira automaticamente a mensagem inválida da fila principal após **3 tentativas**:

```bash
python configurar_dlq.py
```

Em seguida, rode `python consumidor.py` e `python produtor.py`: a mensagem sem `requisicaoId` falhará 3 vezes (`ApproximateReceiveCount` = `1`, `2`, `3`) e, ao expirar o 3º *visibility timeout*, será movida automaticamente para `guias-dlq`:

```bash
aws sqs receive-message --queue-url http://localhost:9324/000000000000/guias-dlq \
  --attribute-names All --endpoint-url http://localhost:9324
```

### Testes unitários automatizados

```bash
python -m unittest discover -s tests/unit -v
```

---

## Resumo dos experimentos executados

| Experimento | Configuração | Processos (`PID`) | Resultado observado | Evidência |
| :--- | :--- | :---: | :--- | :--- |
| **Passo 2** — Subida e fila | ElasticMQ (`9324`) + `VisibilityTimeout=15` | — | Fila `guias` criada (`arn:aws:sqs:elasticmq:000000000000:guias`) | [`01-passo2-fila-elasticmq.png`](./evidencias/01-passo2-fila-elasticmq.png) / [`passo2_fila.txt`](./evidencias/passo2_fila.txt) |
| **Passo 5.1** — 1 consumidor | 20 válidas + 1 inválida | `31736` | Gerou `G-R-001`..`G-R-020`; inválida falhou às `16:42:03` (`'1'`), `16:42:18` (`'2'`) e `16:42:33` (`'3'`) | [`02-passo5-um-consumidor-visibility-timeout.png`](./evidencias/02-passo5-um-consumidor-visibility-timeout.png) / [`passo5_um_consumidor.txt`](./evidencias/passo5_um_consumidor.txt) |
| **Passo 5.2** — 2 consumidores | 20 válidas + 1 inválida em paralelo | `10388` e `35080` | Divisão `10` / `10` (`10388` pegou as ímpares `G-R-001`..`019`; `35080` pegou as pares `G-R-002`..`020`) + reentrega após 15 s | [`03-passo5-dois-consumidores.png`](./evidencias/03-passo5-dois-consumidores.png) / [`passo5_dois_consumidores.txt`](./evidencias/passo5_dois_consumidores.txt) |
| **Opcional** — DLQ | `guias-dlq` (`maxReceiveCount=3`) | `21400` | Inválida falhou 3 vezes (`16:43:05`, `16:43:20`, `16:43:35`) e foi movida automaticamente para `guias-dlq` | [`04-opcional-dlq.png`](./evidencias/04-opcional-dlq.png) / [`passo5_opcional_dlq.txt`](./evidencias/passo5_opcional_dlq.txt) |

---

## Perguntas e respostas

### 1. Por que o consumidor só apaga a mensagem depois de processar? O que aconteceria se apagasse antes?

O consumidor só chama `sqs.delete_message(...)` **depois** que `processar(...)` termina sem exceção porque o `delete_message` funciona como a confirmação positiva (*acknowledgment* / ACK) de que o trabalho foi concluído com sucesso. Enquanto o consumidor está processando, a mensagem não é apagada: ela permanece apenas **invisível** para outros consumidores durante o *visibility timeout*.

Se o consumidor apagasse a mensagem **antes** de processar (logo após o `receive_message`) e ocorresse uma exceção de validação, queda de energia, falta de memória (OOM), erro de rede com o banco de dados ou reinício do container no meio do processamento, **a mensagem seria perdida definitivamente**, violando a garantia de entrega *pelo menos uma vez* (*at-least-once*) — no contexto do Rota Vital, uma requisição hospitalar ficaria sem guia de transporte emitida e sem rastreio da falha.

### 2. Com dois consumidores, como as mensagens se dividiram? A ordem foi mantida? O que a documentação do SQS diz sobre ordem nas filas padrão?

No nosso teste prático ([`passo5_dois_consumidores.txt`](./evidencias/passo5_dois_consumidores.txt)), com dois processos executando `consumidor.py` simultaneamente (`PID 10388` no Terminal 1 e `PID 35080` no Terminal 2) já aguardando em *long polling* (`WaitTimeSeconds=10`), as 20 mensagens válidas **dividiram-se exatamente metade para cada processo (10 guias para cada `PID`) de forma intercalada**:
- **Terminal 1 (`PID 10388`)**: processou as 10 requisições ímpares (`G-R-001`, `G-R-003`, ..., `G-R-019`) e também recebeu a mensagem inválida (`16:42:41` com `ApproximateReceiveCount: '1'` e `16:42:56` com `'2'`);
- **Terminal 2 (`PID 35080`)**: processou as 10 requisições pares (`G-R-002`, `G-R-004`, ..., `G-R-020`).

Quanto à **ordem**: embora dentro de cada terminal isolado a sequência relativa (`001, 003, 005...` e `002, 004, 006...`) tenha parecido crescente no ambiente local de baixa latência, **a ordem global de conclusão entre os dois processos concorrentes não é garantida** — dois *workers* paralelos executam em velocidades independentes no sistema operacional (por exemplo, `G-R-002` no `PID 35080` pode finalizar antes de `G-R-001` no `PID 10388`), e qualquer falha temporária desloca aquela mensagem para ser reprocessada somente 15 segundos depois, fora de posição.

Segundo a **documentação oficial do Amazon SQS para filas padrão (*Standard Queues*)**, elas oferecem apenas **ordenação de melhor esforço (*best-effort ordering*)**: o SQS faz o possível para preservar a ordem de envio, mas ocasionalmente mensagens podem ser entregues fora da sequência original devido à arquitetura distribuída de alta disponibilidade. Quando a aplicação exige ordem estrita e preservação exata de sequência por grupo, deve-se utilizar uma **fila FIFO (`*.fifo`)** com `MessageGroupId`.

### 3. A fila padrão garante entrega pelo menos uma vez, e a mesma mensagem pode chegar duas vezes. O que isso exige do consumidor? Como vocês o tornariam idempotente?

A entrega **pelo menos uma vez (*at-least-once delivery*)** significa que o SQS garante que a mensagem não será perdida, mas **pode entregá-la mais de uma vez** (seja pela replicação interna distribuída das filas Standard, seja porque um consumidor processou a mensagem, demorou mais que o *visibility timeout* ou caiu logo antes de executar `delete_message`).

Isso exige que o consumidor seja **idempotente**: processar a mesma mensagem `N` vezes deve produzir exatamente o mesmo efeito final no sistema que processá-la uma única vez, sem gerar guias duplicadas, cobranças repetidas ou reservas dobradas de bolsas de sangue.

**Como tornar o consumidor do Rota Vital idempotente:**
1. **Chave natural / chave de idempotência**: usar `requisicaoId` (que é único por requisição hospitalar, ex.: `R-001`) como chave de idempotência.
2. **Restrição de unicidade + escrita atômica no banco**: criar uma constraint `UNIQUE (requisicao_id)` na tabela `guias_transporte` do PostgreSQL e gravar com `INSERT INTO guias_transporte (codigo_guia, requisicao_id, hospital) VALUES (...) ON CONFLICT (requisicao_id) DO NOTHING` (ou gravação condicional `attribute_not_exists(requisicaoId)` no DynamoDB / `SET NX` no Redis).
3. **Confirmação limpa em duplicatas**: se o banco indicar que `R-001` já possui a guia `G-R-001` emitida, o consumidor apenas registra em log que a mensagem já foi processada anteriormente e chama `sqs.delete_message(...)` normalmente para retirá-la da fila.

### 4. Expliquem o visibility timeout com o que viram na mensagem inválida. Para que serve uma DLQ?

O **visibility timeout** (configurado em `15` segundos na fila `guias`) é a janela de tempo durante a qual uma mensagem entregue a um consumidor por `receive_message` fica **oculta** para os demais consumidores enquanto aguarda processamento e confirmação.
- Na prática ([`passo5_um_consumidor.txt`](./evidencias/passo5_um_consumidor.txt)), quando a 21ª mensagem (`{"hospital": "H-Recife"}`, sem `requisicaoId`) chegou ao consumidor, `processar()` lançou `ValueError("mensagem sem requisicaoId")`, o fluxo caiu no `except` e **`sqs.delete_message` não foi executado**.
- Durante os 15 segundos seguintes, a mensagem permaneceu invisível na fila; assim que o *visibility timeout* expirou sem confirmação, o ElasticMQ tornou a mensagem visível novamente e a reentregou pontualmente a cada 15 segundos (`16:42:03` com `ApproximateReceiveCount: '1'`, `16:42:18` com `'2'` e `16:42:33` com `'3'`). No experimento opcional ([`passo5_opcional_dlq.txt`](./evidencias/passo5_opcional_dlq.txt)), após a 3ª falha (`16:43:05`, `16:43:20`, `16:43:35`), a mensagem deixou de voltar para `guias` e foi movida automaticamente para `guias-dlq`.

**Para que serve uma DLQ (*Dead Letter Queue* / fila de mensagens mortas):**
Uma DLQ é uma fila separada associada à fila principal por meio de uma *Redrive Policy* com um número máximo de tentativas (`maxReceiveCount`, por exemplo `3`). Quando uma mensagem falha repetidamente e atinge `maxReceiveCount` sem ser confirmada, o SQS a move automaticamente da fila principal para a DLQ. Isso serve para:
- **Isolar mensagens defeituosas (*poison pills*)** para que não fiquem voltando infinitamente, consumindo CPU, logs e cota de requisições dos consumidores;
- **Preservar o payload e os metadados do erro** sem perder a mensagem, permitindo configurar alarmes (ex.: CloudWatch Alarm quando `ApproximateNumberOfMessagesVisible > 0` na DLQ), inspecionar a causa-raiz, corrigir o bug ou o dado e reprocessar (*redrive*) depois.

### 5. No Rota Vital, qual a diferença entre o hospital chamar a emissão de guia diretamente (síncrono) e passar por uma fila (assíncrono)? O que se ganha e o que se perde?

No contexto do **Rota Vital** (onde `AlocacaoController` recebe requisições hospitalares e `TransferenciaService` despacha bolsas de hemocomponentes com emissão de guia de transporte):

- **Chamada direta (síncrona via HTTP/REST)**: o hospital (ou o serviço de alocação) faz `POST /guias` e permanece bloqueado aguardando o serviço emissor validar dados, consultar rota/estoque, gerar a guia e devolver `201 Created` na mesma requisição HTTP.
- **Passando por uma fila (assíncrona via SQS)**: a API valida o pedido mínimo, publica o evento/mensagem na fila `guias` em poucos milissegundos e responde imediatamente `202 Accepted` (com um protocolo/`requisicaoId`), enquanto os consumidores processam a emissão da guia em segundo plano.

**O que se ganha com a fila (assíncrono):**
1. **Desacoplamento temporal e resiliência (disponibilidade)**: se o gerador de guias (ou uma integração externa como cálculo de rota/PDF) estiver lento, em manutenção ou reiniciar, o hospital continua registrando requisições normalmente — as mensagens ficam retidas com segurança na fila até os consumidores voltarem.
2. **Absorção de picos de carga (*load leveling / backpressure*)**: numa emergência regional ou campanha crítica em que dezenas de hospitais disparam requisições ao mesmo tempo, a fila amortece o pico e os consumidores processam no ritmo suportado pelo banco PostgreSQL, sem derrubar o backend por exaustão de conexões.
3. **Retentativa automática e escalabilidade horizontal simples**: falhas transitórias são reprocessadas automaticamente após o *visibility timeout*, e basta subir mais processos consumidores (`consumidor.py`) para dividir o trabalho.

**O que se perde (trade-offs):**
1. **Sem resultado imediato na resposta HTTP (consistência eventual)**: o hospital não recebe o número/documento final da guia na mesma chamada; a interface precisa consultar o status depois (*polling* em `GET /requisicoes/{id}/guia`), abrir WebSocket/SSE ou receber *webhook*/notificação quando a guia ficar pronta.
2. **Maior complexidade arquitetural e operacional**: passa a ser obrigatório lidar com **idempotência** nos consumidores, mensagens fora de ordem, monitoramento de atraso da fila (*queue lag*), configuração e tratamento de **DLQ** para mensagens inválidas e rastreamento distribuído (*correlation ID*) entre produtor e consumidor.

---

## Evidências

Todos os prints de terminal (`.png`) e registros brutos (`.txt`) dos comandos executados podem ser gerados automaticamente com `python gerar_evidencias.py` e ficam armazenados na pasta [`evidencias/`](./evidencias):

- [`01-passo2-fila-elasticmq.png`](./evidencias/01-passo2-fila-elasticmq.png) ([log completo](./evidencias/passo2_fila.txt)) — Container `softwaremill/elasticmq-native` ativo na porta `9324` e criação da fila `guias` com `VisibilityTimeout=15`;
- [`02-passo5-um-consumidor-visibility-timeout.png`](./evidencias/02-passo5-um-consumidor-visibility-timeout.png) ([log completo](./evidencias/passo5_um_consumidor.txt)) — Execução do `produtor.py` (21 mensagens) + 1 consumidor gerando `G-R-001`..`G-R-020` e a mensagem inválida voltando a cada 15 s com `ApproximateReceiveCount` subindo (`1`, `2`, `3`);
- [`03-passo5-dois-consumidores.png`](./evidencias/03-passo5-dois-consumidores.png) ([log completo](./evidencias/passo5_dois_consumidores.txt)) — Dois terminais com `consumidor.py` (PIDs distintos) dividindo as 20 mensagens e recebendo a reentrega da mensagem inválida;
- [`04-opcional-dlq.png`](./evidencias/04-opcional-dlq.png) ([log completo](./evidencias/passo5_opcional_dlq.txt)) — *(Opcional)* Execução de `configurar_dlq.py` movendo a mensagem inválida para `guias-dlq` após 3 tentativas.

---

## Uso de IA (PO-CESAR-021)

- **Ferramenta**: Antigravity (Google DeepMind) integrada ao ambiente local de desenvolvimento.
- **Finalidade**: apoio na estruturação dos scripts do Caminho A (`consumidor.py`, `produtor.py`, `configurar_dlq.py`, `preparar_fila.ps1` e `gerar_evidencias.py`), implementação dos testes unitários (`tests/unit/test_mensageria.py`) e organização deste `README.md`.
- **Como foi validado**: verificação automatizada da lógica de publicação, confirmação pós-processamento (`delete_message`) e retenção em falha via testes unitários (`python -m unittest discover -s tests/unit -v`), subida do container Docker `softwaremill/elasticmq-native` na porta `9324`, execução real no terminal local do estudante com 1 e 2 consumidores para captura dos prints em `evidencias/` e gravação do vídeo demonstrativo, além da revisão autoral das respostas conceituais aplicadas ao domínio do Rota Vital.
