$env:AWS_ACCESS_KEY_ID = "x"
$env:AWS_SECRET_ACCESS_KEY = "x"
$env:AWS_DEFAULT_REGION = "us-east-1"

Write-Host "Recriando fila 'guias' no ElasticMQ (VisibilityTimeout=15)..." -ForegroundColor Cyan
$ErrorActionPreference = "Continue"
python -m awscli sqs delete-queue --queue-url http://localhost:9324/000000000000/guias --endpoint-url http://localhost:9324 2>$null | Out-Null

$ErrorActionPreference = "Stop"
python -m awscli sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 --endpoint-url http://localhost:9324
python -m awscli sqs get-queue-attributes --queue-url http://localhost:9324/000000000000/guias --attribute-names VisibilityTimeout QueueArn --endpoint-url http://localhost:9324
