# Proyecto-aws-rekognition

# ☁️ Detector de Objetos Resiliente con AWS Rekognition (Serverless)

Aplicación web *Serverless* basada en eventos para el análisis automático de imágenes mediante Inteligencia Artificial (**Amazon Rekognition**), desplegada 100% mediante Infraestructura como Código (IaC) con Python y **Boto3**, incorporando patrones de tolerancia a fallos y aislamiento mediante colas de mensajes muertos (**Dead-Letter Queues**).

---

## 🏗️ Arquitectura del Sistema

El sistema opera de manera completamente asíncrona y desacoplada para garantizar alta disponibilidad y resiliencia ante picos de carga o errores de procesamiento:

```mermaid
flowchart LR
    Usuario(["👤 Usuario<br/>(Navegador Web)"])

    subgraph AWS ["☁️ Nube de AWS (Desplegado 100% vía Boto3)"]
        direction LR
        LambdaAPI["⚡ AWS Lambda (API)<br/>Function URL HTTPS"]
        S3[("🪣 Amazon S3<br/>Bucket de Imágenes")]
        SQS[["📨 Amazon SQS<br/>Cola Principal"]]
        DLQ[["🚨 Amazon SQS (DLQ)<br/>Dead-Letter Queue"]]
        LambdaProc["⚡ AWS Lambda (Procesador)<br/>Python 3.11"]
        Rekognition["👁️ Amazon Rekognition<br/>DetectLabels (IA)"]
        DynamoDB[("🗄️ Amazon DynamoDB<br/>Tabla NoSQL")]

        LambdaAPI -- "3. Guarda imagen" --> S3
        S3 -- "4. Evento s3:ObjectCreated" --> SQS
        SQS -- "5. Dispara evento" --> LambdaProc
        SQS -. "Fallo tras 3 reintentos" .-> DLQ
        LambdaProc -- "6. Analiza imagen" --> Rekognition
        Rekognition -- "7. Retorna etiquetas" --> LambdaProc
        LambdaProc -- "8. Guarda resultados" --> DynamoDB
        LambdaAPI <-- "9. Consulta historial" --> DynamoDB
    end

```

    Servicios de AWS Utilizados
AWS Lambda (x2): Ejecución de lógica Serverless. Una función sirve la interfaz web + API REST mediante Lambda Function URL (HTTPS), y otra procesa las imágenes de forma asíncrona.

Amazon S3: Almacenamiento privado de las imágenes subidas y disparador de eventos (s3:ObjectCreated:*).

Amazon SQS + Dead-Letter Queue (DLQ): Desacoplamiento entre la subida y el procesamiento. Configurado con política Redrive (maxReceiveCount: 3) para aislar fallos sin detener el sistema.

Amazon Rekognition: Servicio administrado de visión artificial (DetectLabels) para identificar objetos con un umbral de confianza mínimo del 75%.

Amazon DynamoDB: Base de datos NoSQL bajo demanda (PAY_PER_REQUEST) para almacenar metadatos y etiquetas extraídas.

📁 Estructura del Repositorio
proyecto-aws/
├── backend/
│   ├── api_function.py       # Lambda API: sirve el frontend HTML/JS, sube a S3 y consulta DynamoDB
│   └── lambda_function.py    # Lambda Procesadora: consume SQS, invoca Rekognition y guarda en DynamoDB
├── frontend/
│   └── index.html            # Código fuente de la interfaz web
├── infra/
│   └── deploy.py             # Script de Infraestructura como Código (aprovisionamiento automático)
└── README.md                 # Documentación principal del proyecto

🚀 Guía de Despliegue Automático (Sin Consola Web)
Prerrequisitos
Cuenta de AWS (compatible con AWS Academy Learner Lab usando el rol LabRole o cuenta estándar).

Entorno con Python 3.10+, AWS CLI configurado (us-east-1) y Boto3 instalado (pip install boto3). Recomendado: AWS CloudShell.

Pasos de Instalación
Clonar el repositorio:

Bash
git clone <URL_DE_TU_REPOSITORIO>
cd proyecto-aws/infra
Ejecutar el script de aprovisionamiento:

Bash
python3 deploy.py
El script creará automáticamente la tabla DynamoDB, las colas SQS/DLQ, el bucket S3 con sus notificaciones, empaquetará las funciones Lambda y configurará los permisos públicos.

Acceder a la aplicación:
Al finalizar (~15 segundos), la consola imprimirá la URL pública HTTPS de la aplicación (https://<id>.lambda-url.us-east-1.on.aws/) y la URL de la DLQ para auditoría.

🛡️ Pruebas de Resiliencia y Tolerancia a Fallos
Para demostrar que el sistema no pierde datos ni colapsa ante errores críticos en el procesamiento:

Simulación de fallo: La función lambda_function.py está programada para lanzar una excepción controlada (raise Exception) si el nombre del archivo contiene la palabra ERROR (ej. prueba_ERROR.jpg).

Aislamiento y continuidad: Al subir prueba_ERROR.jpg, SQS reintenta su procesamiento 3 veces y, al persistir el error, traslada el mensaje automáticamente a la Dead-Letter Queue (DLQ) mientras el sistema continúa procesando imágenes válidas de otros usuarios sin interrupciones.

Auditoría desde terminal:
python3 -c "import boto3, json; d=json.load(open('recursos.json')); print(boto3.client('sqs').get_queue_attributes(QueueUrl=d['DLQ_URL'], AttributeNames=['ApproximateNumberOfMessages'])['Attributes'])"

Integrantes del Equipo
Pablo Alessandro Vera Huerta
Perla Selene Guevara Orbe

---

### Cómo crearlo rápido en tu repositorio:
1. En tu repositorio de GitHub, haz clic en **Add file** -> **Create new file**.
2. Escribe exactamente **`README.md`** en el campo del nombre del archivo.
3. Pega el contenido de arriba (recuerda reemplazar `<URL_DE_TU_REPOSITORIO>` y ajustar la sección de integrantes).
4. Haz clic en **Commit changes**.

    Usuario -- "1. Solicita Web (GET)" --> LambdaAPI
    Usuario -- "2. Sube imagen Base64 (POST)" --> LambdaAPI
