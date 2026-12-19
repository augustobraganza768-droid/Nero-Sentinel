# Calidad y publicación · Sentinel 1.0
## Automatización
`python -m unittest discover -s tests -v`: pruebas de unidades, persistencia, incidentes y API; HTTP real simulado en pruebas, no se consulta ningún tercero.
`npm ci --prefix web && npm run build --prefix web`: TypeScript y compilación de producción.
Prueba opcional de navegador: instalar Playwright Python y Chromium, iniciar la demo, y ejecutar `python scripts/browser-smoke.py` (configuraciones NERO_TEST_URL, NERO_TEST_BROWSER, NERO_TEST_SCREENSHOTS opcionales). No es dependencia de la demo.

## Publicar posteriormente
Mantener USD 0 como objetivo. No se ha creado ningún servicio ni se ha desplegado el código en esta etapa. Crear repo nuevo sin archivos `.env`, base, node_modules o venv. Compilar assets en el entorno de despliegue.
Ejemplo orientativo de comando de build para un entorno con Python y Node:
`python -m pip install -r requirements.txt && npm ci --prefix web && npm run build --prefix web`
Arranque, un solo worker:
`python -m uvicorn sentinel.app:app --host 0.0.0.0 --port $PORT`
Mantener NERO_MODE=demo por defecto. Verificar las condiciones actuales del proveedor antes de publicar. No mezclar datos de negocios reales ni prometer funcionamiento continuo con servicios gratuitos.

## Resultados verificados de la entrega (19/12/2026)
- Entorno Python 3.12 aislado, instalado desde requirements.txt: 17 pruebas aprobadas, incluyendo tarea de monitoreo con respuestas simuladas y ausencia de llamadas desde rutas públicas.
- Vite 7.3.8: compilación de producción y TypeScript aprobados; JS 75,65 kB gzip, CSS 4,26 kB gzip.
- npm audit: 0 hallazgos reportados en el momento de comprobación. pip check: ninguna incompatibilidad de dependencias; no constituye un escaneo de vulnerabilidades Python.
- Chromium headless real: 320, 375, 430, 768, 1024 y 1440 px. Navegación por los cinco módulos, período, gráfico, selección personal, historial, filtros, notificaciones y reglas. Comprobación de ancho de documento sin desplazamiento horizontal global y sin errores JS en ese recorrido. No equivale a prueba manual en todos los dispositivos ni a una auditoría completa de accesibilidad.
- No se ejecutaron solicitudes reales a dominios públicos, despliegue cloud, PageSpeed ni pruebas de carga de producción. El modo de demostración está identificado como sintético.
