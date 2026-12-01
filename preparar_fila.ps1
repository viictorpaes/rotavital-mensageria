$ErrorActionPreference = "Stop"

$env:AWS_ACCESS_KEY_ID = "x"
$env:AWS_SECRET_ACCESS_KEY = "x"
$env:AWS_DEFAULT_REGION = "us-east-1"

Write-Host "Recriando fila 'guias' no ElasticMQ (VisibilityTimeout=15)..." -ForegroundColor Cyan
aws sqs delete-queue --queue-url http://localhost:9324/000000000000/guias --endpoint-url http://localhost:9324 2>$null | Out-Null
aws sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 --endpoint-url http://localhost:9324
aws sqs get-queue-attributes --queue-url http://localhost:9324/000000000000/guias --attribute-names VisibilityTimeout QueueArn --endpoint-url http://localhost:9324
