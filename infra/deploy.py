import boto3
import json
import zipfile
import os
import random

iam = boto3.client('iam')
s3 = boto3.client('s3')
sqs = boto3.client('sqs')
dynamodb = boto3.client('dynamodb')
lambda_client = boto3.client('lambda')

ID_UNICO = str(random.randint(10000, 99999))
BUCKET_ARCHIVOS = f"aws-proyecto-uploads-{ID_UNICO}"
TABLA_DB = f"aws-proyecto-db-{ID_UNICO}"
COLA_NOMBRE = f"aws-proyecto-cola-{ID_UNICO}"
DLQ_NOMBRE = f"aws-proyecto-dlq-{ID_UNICO}"
LAMBDA_PROC = f"aws-proyecto-procesador-{ID_UNICO}"
LAMBDA_API = f"aws-proyecto-api-{ID_UNICO}"

print(f"=== INICIANDO DESPLIEGUE AUTOMATICO (ID: {ID_UNICO}) ===")

# 1. Obtener LabRole de AWS Academy
print("1. Obteniendo LabRole de AWS Academy...")
rol_arn = iam.get_role(RoleName='LabRole')['Role']['Arn']

# 2. Crear DynamoDB
print("2. Creando Tabla DynamoDB...")
dynamodb.create_table(
    TableName=TABLA_DB,
    KeySchema=[{'AttributeName': 'id_archivo', 'KeyType': 'HASH'}],
    AttributeDefinitions=[{'AttributeName': 'id_archivo', 'AttributeType': 'S'}],
    BillingMode='PAY_PER_REQUEST'
)

# 3. Crear Colas SQS + DLQ
print("3. Creando Colas SQS y Dead-Letter Queue (Resiliencia)...")
dlq_url = sqs.create_queue(QueueName=DLQ_NOMBRE)['QueueUrl']
dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=['QueueArn'])['Attributes']['QueueArn']

cola_url = sqs.create_queue(
    QueueName=COLA_NOMBRE,
    Attributes={'RedrivePolicy': json.dumps({'deadLetterTargetArn': dlq_arn, 'maxReceiveCount': '3'})}
)['QueueUrl']
cola_arn = sqs.get_queue_attributes(QueueUrl=cola_url, AttributeNames=['QueueArn'])['Attributes']['QueueArn']

sqs_policy = {
    "Version": "2012-10-17",
    "Statement": [{"Effect": "Allow", "Principal": {"Service": "s3.amazonaws.com"}, "Action": "SQS:SendMessage", "Resource": cola_arn}]
}
sqs.set_queue_attributes(QueueUrl=cola_url, Attributes={'Policy': json.dumps(sqs_policy)})

# 4. Crear Bucket de Archivos + CORS + Trigger a SQS
print("4. Creando Bucket S3 para imagenes...")
s3.create_bucket(Bucket=BUCKET_ARCHIVOS)
s3.put_bucket_cors(
    Bucket=BUCKET_ARCHIVOS,
    CORSConfiguration={'CORSRules': [{'AllowedHeaders': ['*'], 'AllowedMethods': ['GET', 'PUT', 'POST'], 'AllowedOrigins': ['*']}]}
)
s3.put_bucket_notification_configuration(
    Bucket=BUCKET_ARCHIVOS,
    NotificationConfiguration={'QueueConfigurations': [{'QueueArn': cola_arn, 'Events': ['s3:ObjectCreated:*']}]}
)

# 5. Crear Lambda Procesadora (IA)
print("5. Desplegando Lambda Procesadora...")
with zipfile.ZipFile("proc.zip", 'w') as z:
    z.write("../backend/lambda_function.py", "lambda_function.py")
with open("proc.zip", 'rb') as f:
    lambda_client.create_function(
        FunctionName=LAMBDA_PROC, Runtime='python3.11', Role=rol_arn,
        Handler='lambda_function.lambda_handler', Code={'ZipFile': f.read()},
        Timeout=15, Environment={'Variables': {'TABLE_NAME': TABLA_DB}}
    )
os.remove("proc.zip")
lambda_client.create_event_source_mapping(EventSourceArn=cola_arn, FunctionName=LAMBDA_PROC, BatchSize=1)

# 6. Crear Lambda API + Web Hosting + Function URL
print("6. Desplegando Aplicacion Web y API en Lambda...")
with zipfile.ZipFile("api.zip", 'w') as z:
    z.write("../backend/api_function.py", "api_function.py")
with open("api.zip", 'rb') as f:
    lambda_client.create_function(
        FunctionName=LAMBDA_API, Runtime='python3.11', Role=rol_arn,
        Handler='api_function.lambda_handler', Code={'ZipFile': f.read()},
        Timeout=15, Environment={'Variables': {'TABLE_NAME': TABLA_DB, 'BUCKET_NAME': BUCKET_ARCHIVOS}}
    )
os.remove("api.zip")

lambda_client.add_permission(
    FunctionName=LAMBDA_API, StatementId='PublicAccess', Action='lambda:InvokeFunctionUrl',
    Principal='*', FunctionUrlAuthType='NONE'
lambda_client.add_permission(FunctionName=LAMBDA_API, StatementId='PublicInvokeFunction', Action='lambda:InvokeFunction', Principal='*', InvokedViaFunctionUrl=True)
)
api_url = lambda_client.create_function_url_config(
    FunctionName=LAMBDA_API, AuthType='NONE',
    Cors={'AllowOrigins': ['*'], 'AllowMethods': ['*'], 'AllowHeaders': ['*']}
)['FunctionUrl']

with open("recursos.json", "w") as f:
    json.dump({
        "BUCKET_ARCHIVOS": BUCKET_ARCHIVOS,
        "TABLA_DB": TABLA_DB, "COLA_URL": cola_url, "DLQ_URL": dlq_url,
        "LAMBDA_PROC": LAMBDA_PROC, "LAMBDA_API": LAMBDA_API
    }, f)

print("\n========================================================")
print("¡DESPLIEGUE 100% COMPLETADO SIN TOCAR LA CONSOLA WEB!")
print(f"ABRE TU APLICACION WEB AQUI:\n{api_url}")
print(f"\nURL DE TU DEAD-LETTER QUEUE (Para pruebas de resiliencia):\n{dlq_url}")
print("========================================================")
