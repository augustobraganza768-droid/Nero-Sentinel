# NERO Sentinel Core — Identity 1.0.1
Parche incremental sobre Sentinel Command Signature 1.0. Reproduce el favicon compartido de Commerce y Business y el emblema compacto de Business para navegación, pie e Intelligence (aro discreto). El emblema 3D Signature se mantiene en la portada principal. El historial explica que la latencia es la duración de respuesta aun cuando falla y que los 503 de la demo son ficticios. Sin modificar las comprobaciones, la base ni los módulos funcionales.
 
Detener el servidor (Ctrl+C); extraer dentro de la raíz existente (contiene requirements.txt). El frontend compilado se incluye; no es necesario npm ni reinstalar Python. Reiniciar con:

```powershell
.\.venv\Scripts\python.exe -m uvicorn sentinel.app:app --host 127.0.0.1 --port 8000
```

Si el favicon queda en caché, abrir pestaña de incógnito. Se conservan los archivos antiguos hashed sin referencia; no es necesario borrarlos. En un futuro build Vite los reemplazará. 18 pruebas Python, TypeScript y compilación Vite aprobadas.
