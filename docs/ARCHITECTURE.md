# Arquitectura y requisitos · Sentinel Core
## Sistema
Browser (React/TS, mismo origen) → REST API FastAPI → repositorio SQLAlchemy/SQLite

Tarea periódica (lifespan FastAPI, un solo worker) → catálogo del operador → DNS validado → conexión HTTPS a IP fijada con SNI del dominio → cabeceras HTTP → resultado → repositorio / máquina de estados de incidentes.

Módulos independientes:
- config.py: modos, destinos y frecuencia de 300–3600 s.
- probe.py: transporte de comprobaciones reales; generador de escenarios sintéticos.
- store.py: persistencia, deduplicación por monitor/fecha, reglas de incidentes, agregación y retención.
- app.py: servidor HTTP, endpoints de lectura, tarea periódica, cabeceras.
- web/src: interfaz, gráficos HTML/CSS accesibles por control de rango; estado personal local.

Check: id, monitor_id, observed_at UTC, ok, latency_ms nullable, status_code nullable, razón acotada.
Incident: id, monitor_id, opened_at, resolved_at nullable, razón.
La base de demo es distinta de la real. No hay credenciales ni respuestas remotas guardadas.

## Contratos HTTP
GET /api/v1/health: estado básico del proceso y modo. No inicia solicitudes remotas.
GET /api/v1/overview?hours=24|168: telemetría, intervalos agrupados, últimos 15 checks por monitor e incidentes del período (máximo 200).
El JSON informa modo, hora de consulta y frecuencia. Un intervalo sin muestra tiene valores null; no cuenta como éxito/fracaso. La disponibilidad = éxitos/muestras. La media de latencia solo considera éxitos y se pondera por cantidad de muestras.
Los incidentes se detectan con dos resultados observados fallidos consecutivos y se resuelven con dos éxitos consecutivos. Los intervalos sin muestreo no implican una duración de indisponibilidad real; duración mostrada = tiempo desde detección hasta resolución o consulta.
Estado desconocido después de >2 intervalos + 20 s desde el último check. Se revisa el vencimiento aproximadamente cada 30 s; no se ejecutan checks solapados. Los checks se conservan 30 días.

## Controles de seguridad
- No existe POST/PUT/DELETE de monitores expuesto; catálogo exacto en código.
- HTTPS/443 únicamente, sin credenciales ni query, sin proxy, sin redirecciones. Se rechaza cualquier DNS con IP privada/no global/reservada, incluida mezcla de públicas/privadas. Se conecta a una IP validada, mantiene verificación TLS/SNI y no lee cuerpo remoto.
- Timeout de socket 8 s. DNS depende del resolvedor del sistema. Monitoreo acotado a tres destinos reales, periodicidad mínima 5 min, sin reintentos.
- Consulta pública limitada a períodos previstos; caché de 10 s, bloqueo de concurrencia por snapshot, limitador en memoria 60/min por IP de conexión y máximo 2048 entradas. Detrás de proxy, se puede compartir cuota; no es garantía anti-DDoS.
- Cabeceras CSP, no embebido y política de permisos; sin envío de datos personales ni servicios de IA.
- No se han probado amenazas de escala de producción ni se promete seguridad absoluta. Antes de ampliar a clientes o soportar URLs de terceros, requiere control de propiedad, autenticación, aislamiento/red de salida, observabilidad y revisión independiente.

## Decisiones
Un proceso y SQLite reducen infraestructura. React/Vite conserva la experiencia adquirida con Business. El modo público sin autenticación evita mutaciones compartidas: el visitante personaliza su lista localmente sobre la selección autorizada ya monitorizada. No se ofrece registro de cuentas ni creación libre de monitores.
