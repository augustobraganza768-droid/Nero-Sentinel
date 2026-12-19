# NERO Sentinel — Command Signature 1.0
**Julio Augusto Braganza · NERO Professional Foundation 2027**

Plataforma de observabilidad HTTP de propósito educativo y portafolio. React/TypeScript/Vite + FastAPI/Python + SQLAlchemy/SQLite. Backend y frontend utilizan un mismo origen en el modo compilado. No solicita credenciales, no contiene integraciones pagas ni realiza consultas externas por defecto.

## Inicio rápido (Windows, PowerShell)

Extraer este proyecto en una carpeta nueva. Abrirla en VS Code. Incluye el frontend compilado: **no necesitas Node para iniciar la demo**. Requisito: Python 3.12 o superior compatible con las dependencias (recomendado 3.12). Si no tienes el lanzador `py`, usa `python` si corresponde a esa versión.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn sentinel.app:app --host 127.0.0.1 --port 8000
```

Abre **http://127.0.0.1:8000**. Detener con Ctrl+C. La demo crea una base local con 24 h de datos sintéticos y genera muestras periódicas (aprox. 5 min). Para ver el comportamiento vacío/interrupciones, no hace falta modificar la base.

### Pruebas y compilación desde código fuente

En otra terminal, desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm ci --prefix web
npm run build --prefix web
```

Node 24 para reconstruir el frontend. Vite puede servir también una vista de desarrollo `npm run dev --prefix web` en http://127.0.0.1:5173 con proxy al backend local en 8000. Reiniciar el backend si se recompila por primera vez sin dist.

## Módulos
- **Vista general:** disponibilidad basada en muestras, latencia exitosa media, servicios operativos e incidentes abiertos.
- **Monitores:** selección personal de catálogo previamente autorizado, búsqueda e historial. No permite agregar una URL arbitraria. Preferencias guardadas solo en el navegador.
- **Incidentes:** dos fallos consecutivos abren; dos éxitos consecutivos resuelven. Una sola comprobación fallida se muestra como en observación.
- **Alertas:** eventos internos de apertura/cierre; lectura local en navegador.
- **NERO Intelligence:** reglas explicables sobre incidentes, latencia y falta de muestras. No es IA generativa.
- **Gráficos:** períodos 24 h y 7 días, detalles de intervalo mediante puntero o teclado; datos ausentes se conservan como nulos.

## Demo y modo real
El modo predeterminado `demo` utiliza exclusivamente datos sintéticos, identificados en la interfaz y respuesta API. No toca los sitios reales. El modo `live` arranca sin historial ficticio y consulta solo los destinos exactos en `sentinel/config.py`. Confirma propiedad y autorización de todas las URLs antes de habilitarlo; si algún dominio ha cambiado, corrige el catálogo del operador y revisa la allowlist. Nunca se registra una URL por entrada pública.

```powershell
$env:NERO_MODE="live"
.\.venv\Scripts\python.exe -m uvicorn sentinel.app:app --host 127.0.0.1 --port 8000
```

Para volver a la demo, detener el servidor, ejecutar `$env:NERO_MODE="demo"` y reiniciar. No se mezclan las bases: `data/sentinel-demo.sqlite3` y `data/sentinel-live.sqlite3`. La selección de monitores no modifica el catálogo ni la frecuencia. Se conservan 30 días de muestras y de incidentes cerrados; los incidentes abiertos no expiran automáticamente.

## Alcance y límites
- Comprobación de respuesta HTTP 2xx en sitios/API; no inspecciona bases de datos, CPU, logs, trazas distribuidas ni integridad del cuerpo remoto. Un 3xx no se sigue ni se considera exitoso.
- Las métricas representan observaciones, no disponibilidad garantizada; datos ausentes y períodos sin proceso activo no son caídas confirmadas. Las incubaciones de hosting pueden producir tiempos de espera.
- Un único proceso/worker. SQLite local sin persistencia garantizada en infraestructura efímera. No es un NOC comercial ni una auditoría de seguridad certificada.
- La API pública es de lectura; no hay cuentas, secretos, correo ni configuración remota. El catálogo del operador y los límites son intencionalmente pequeños.
- El motor de red usa `http.client` y un socket HTTPS validado para fijar IP y conservar SNI/TLS. HTTPX se utiliza para pruebas de API, no como transporte de comprobación. DNS usa el resolvedor del sistema y la latencia incluye resolución/conexión/cabeceras.
- La demostración pública puede alojarse después en una opción gratuita compatible. En hosting suspendido no hay monitoreo 24/7; sin disco persistente el historial local se pierde tras reinicios del contenedor.

Documentación: [Arquitectura](docs/ARCHITECTURE.md) · [Pruebas y publicación](docs/QUALITY.md)
