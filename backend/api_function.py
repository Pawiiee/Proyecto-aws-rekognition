import json
import boto3
import base64
import os

s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

BUCKET_NAME = os.environ.get('BUCKET_NAME')
TABLE_NAME = os.environ.get('TABLE_NAME')
table = dynamodb.Table(TABLE_NAME)

HTML_WEB = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Analizador IA - Proyecto AWS</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; padding: 20px; background: #f4f6f9; }
        .card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); margin-bottom: 20px; }
        button { background: #ff9900; color: white; border: none; padding: 10px 20px; border-radius: 5px; cursor: pointer; font-weight: bold; }
        button:hover { background: #e68a00; }
        .tag { background: #232f3e; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px; margin-right: 5px; }
    </style>
</head>
<body>
    <h1>Detector de Objetos con AWS Rekognition</h1>
    <div class="card">
        <h3>1. Sube una imagen (JPG o PNG)</h3>
        <p><small>Tip para prueba de resiliencia: si el nombre contiene <b>ERROR</b>, fallará intencionalmente e irá a la DLQ.</small></p>
        <input type="file" id="archivoInput" accept="image/jpeg, image/png">
        <button onclick="subirImagen()">Subir y Analizar</button>
        <p id="estado"></p>
    </div>

    <div class="card">
        <h3>2. Resultados Procesados <button onclick="cargarResultados()" style="float:right; background:#232f3e;">Actualizar</button></h3>
        <div id="lista">Cargando...</div>
    </div>

    <script>
        const API_URL = window.location.origin + window.location.pathname;

        function subirImagen() {
            const input = document.getElementById('archivoInput');
            if (!input.files.length) return alert("Selecciona una imagen primero");
            const file = input.files[0];
            const estado = document.getElementById('estado');
            estado.innerText = "Subiendo imagen a AWS...";

            const reader = new FileReader();
            reader.onload = async function() {
                try {
                    const base64Data = reader.result.split(',')[1];
                    const res = await fetch(`${API_URL}?accion=subir`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ archivo: file.name, contenido: base64Data })
                    });
                    const data = await res.json();
                    if (!res.ok) throw new Error(data.error || "Error al subir");

                    estado.innerText = "¡Subida exitosa a S3! Esperando 5 segundos a que SQS y Rekognition la procesen...";
                    setTimeout(cargarResultados, 5000);
                } catch (err) {
                    estado.innerText = "Error: " + err.message;
                }
            };
            reader.readAsDataURL(file);
        }

        async function cargarResultados() {
            const lista = document.getElementById('lista');
            lista.innerHTML = "<p>Consultando DynamoDB...</p>";
            try {
                const res = await fetch(`${API_URL}?accion=listar&t=${Date.now()}`);
                const data = await res.json();
                if (!data.resultados || !data.resultados.length) {
                    lista.innerHTML = "<p>Aún no hay imágenes procesadas.</p>";
                    return;
                }
                lista.innerHTML = data.resultados.map(item => `
                    <div style="border-bottom:1px solid #eee; padding:10px 0;">
                        <strong>Archivo:</strong> ${item.id_archivo} <br>
                        <strong>Fecha:</strong> ${item.fecha} <br>
                        <div style="margin-top:5px;">
                            ${(item.etiquetas || []).map(t => `<span class="tag">${t}</span>`).join('')}
                        </div>
                    </div>
                `).join('');
            } catch (e) {
                lista.innerHTML = "<p style='color:red;'>Error conectando con la API: " + e.message + "</p>";
            }
        }
        cargarResultados();
    </script>
</body>
</html>"""

def lambda_handler(event, context):
    params = event.get('queryStringParameters') or {}
    accion = params.get('accion', 'web')

    if accion == 'web':
        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'text/html; charset=utf-8'},
            'body': HTML_WEB
        }

    if accion == 'subir':
        try:
            body_raw = event.get('body', '{}')
            if event.get('isBase64Encoded'):
                body_raw = base64.b64decode(body_raw).decode('utf-8')
            data = json.loads(body_raw)
            nombre = data['archivo']
            imagen_bytes = base64.b64decode(data['contenido'])
            
            s3.put_object(Bucket=BUCKET_NAME, Key=nombre, Body=imagen_bytes)
            return responder(200, {'mensaje': 'Guardado en S3', 'archivo': nombre})
        except Exception as e:
            return responder(500, {'error': str(e)})

    items = table.scan().get('Items', [])
    return responder(200, {'resultados': items})

def responder(status, body):
    return {
        'statusCode': status,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps(body)
    }
