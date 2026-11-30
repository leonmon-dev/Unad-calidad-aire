# Calidad del aire en Colombia: dashboard de PM2.5

Dashboard interactivo hecho con Streamlit sobre el dataset *Calidad del Aire en Colombia (Promedio Anual)* del IDEAM. Es la Tarea 4 de Programación para el análisis de datos (UNAD). Tomé el análisis exploratorio de la Tarea 3 y lo pasé a un formato que pueda leer alguien que no sabe estadística.

**Dashboard publicado:** _pendiente de desplegar en Streamlit Community Cloud (aquí va el enlace)_

![Captura del dashboard](docs/captura_dashboard.png)

## De qué trata

El IDEAM reúne en SISAIRE las mediciones de calidad del aire de las autoridades ambientales del país. El dataset resume cada año y cada estación con su promedio, mediana, percentil 98, máximo, número de datos y excedencias. De todos los contaminantes me quedé con el **PM2.5**, las partículas finas que llegan hasta los pulmones, medido en 24 horas: 1.292 registros anuales de 317 estaciones entre 2011 y 2025.

Elegí este conjunto porque es público, oficial y se usa para revisar la Resolución 2254 de 2017, y porque trae mañas que obligan a limpiar antes de concluir: el 45,5 % de las filas eran copias exactas y los 49 nombres de departamento eran en realidad 24. El dashboard deja filtrar por departamento, tipo de estación, años y cobertura del año, y cada gráfico y cada cifra se recalcula al instante. Incluye la prueba estadística de la Tarea 3 (estaciones fijas frente a indicativas) y una narrativa de hallazgos para un lector no técnico.

## Hallazgos principales

- El PM2.5 promedio es de 16,2 µg/m³ (mediana de 15,0). Solo el 0,9 % de los registros cumple la guía de la OMS (5 µg/m³) y apenas el 9 % supera el límite nacional de 25 µg/m³.
- La media nacional pasó de 23,6 µg/m³ en 2016 a 12,1 en 2025, pero los registros por año pasaron de 14 en 2011 a 148 en 2025, así que parte de la bajada puede ser un cambio en dónde se mide.
- Las estaciones fijas promedian 16,4 µg/m³ y las indicativas 14,5 (prueba t de Welch, p ≈ 0,0097). Es una diferencia frágil: se mantiene con registros de buena cobertura (aunque son solo 15 de indicativas) y desaparece al contar cada estación una vez. Las indicativas cubren en promedio el 24 % del año.
- Antioquia (18,0) y Bogotá (17,6) no difieren de forma significativa (p ≈ 0,46).
- Los tres valores más altos (60 a 69 µg/m³), de Arauca en 2019, salen de estaciones indicativas que midieron apenas el 16 % del año. No representan un año completo.

## Cómo correrlo en tu computador

1. Clona el repositorio y entra en la carpeta:
   ```bash
   git clone https://github.com/USUARIO/NOMBRE-DEL-REPO.git
   cd NOMBRE-DEL-REPO
   ```
2. Crea un entorno virtual (opcional, pero ordenado) e instala las dependencias:
   ```bash
   python -m venv .venv
   source .venv/bin/activate      # en Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Lanza la app:
   ```bash
   streamlit run app.py
   ```
   Se abre en http://localhost:8501.

`dataset.csv` es el archivo original de datos.gov.co, sin modificar (el portal lo descarga con un nombre largo con la fecha; aquí se renombró). La app hace la limpieza al cargarlo (quita duplicados, normaliza los departamentos y filtra PM2.5 a 24 horas), igual que en la Tarea 3. Si quieres bajarlo de nuevo, está en el [portal de datos abiertos](https://www.datos.gov.co/Ambiente-y-Desarrollo-Sostenible/Calidad-Del-Aire-En-Colombia-Promedio-Anual-/kekd-7v7h) (conjunto `kekd-7v7h`); descárgalo como CSV y guárdalo como `dataset.csv` junto a `app.py`.

## Archivos

| Archivo | Para qué sirve |
| --- | --- |
| `app.py` | Código del dashboard |
| `dataset.csv` | Datos originales del IDEAM |
| `requirements.txt` | Librerías necesarias |

## Autor

Oscar Leonardo Palomino Camelo · Programación para el análisis de datos (203008069) · Universidad Nacional Abierta y a Distancia (UNAD) · Noviembre de 2026

Datos: IDEAM. (2026). *Calidad del aire en Colombia (promedio anual)* [Conjunto de datos]. Datos Abiertos Colombia.
