import json
import boto3
import urllib.parse
import os
from datetime import datetime

s3 = boto3.client('s3')
rekognition = boto3.client('rekognition')
dynamodb = boto3.resource('dynamodb')

TABLE_NAME = os.environ.get('TABLE_NAME')
table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    for record in event['Records']:
        s3_event = json.loads(record['body'])
        if 'Records' not in s3_event:
            continue
            
        for s3_rec in s3_event['Records']:
            bucket = s3_rec['s3']['bucket']['name']
            key = urllib.parse.unquote_plus(s3_rec['s3']['object']['key'])
            
            # SIMULACION DE FALLO PARA PRUEBA DE RESILIENCIA
            if "ERROR" in key.upper():
                print(f"Fallo simulado provocado por el archivo: {key}")
                raise Exception("Error critico simulado para probar la Dead-Letter Queue")
            
            # Llamar a IA (Amazon Rekognition)
            response = rekognition.detect_labels(
                Image={'S3Object': {'Bucket': bucket, 'Name': key}},
                MaxLabels=5,
                MinConfidence=75
            )
            
            etiquetas = [label['Name'] for label in response['Labels']]
            
            # Guardar en DynamoDB
            table.put_item(
                Item={
                    'id_archivo': key,
                    'fecha': datetime.utcnow().isoformat(),
                    'etiquetas': etiquetas,
                    'estado': 'PROCESADO'
                }
            )
            print(f"Exito procesando {key}: {etiquetas}")
            
    return {'statusCode': 200, 'body': json.dumps('Procesado')}
