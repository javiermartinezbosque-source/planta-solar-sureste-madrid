# ¿Dónde pondrías una planta solar en el sureste de Madrid?

Estudio de emplazamiento para una planta fotovoltaica de unos **50 MWp (100 ha)** en la comarca de
Las Vegas (Madrid), con datos abiertos, QGIS y Python. Primero descarta el suelo donde no conviene
construir, después puntúa el resto y por último comprueba si el resultado aguanta un cambio de criterios.

![Zonas candidatas](figuras/2_candidatas.png)

## Resultados principales

- **Solo el 31 % de la comarca** (40.206 de 128.164 ha) queda libre de exclusiones ambientales, urbanísticas y técnicas.
- Hay **26 zonas de al menos 100 ha** con aptitud alta (7.884 ha). Las cinco mejores están en
  **Perales y Morata de Tajuña**, a menos de 5 km de la subestación de Morata (400/220 kV).
- Esas cinco se mantienen en cabeza en **al menos el 97 % de los sorteos** al variar los pesos ±50 %.
- **El resultado depende de la conexión a la red.** Sin ese criterio, las cinco primeras cambian por completo.

## 1. Exclusiones

![Exclusiones](figuras/1_exclusiones.png)

| Criterio | Superficie (ha) | % acumulado excluido |
|---|---:|---:|
| Red Natura 2000: ZEPA | 28.824 | 22,5 |
| Red Natura 2000: ZEC | 31.974 | 24,9 |
| Espacios naturales protegidos | 14.809 | 25,0 |
| Humedales catalogados + 100 m | 626 | 25,0 |
| Montes de utilidad pública y preservados | 6.910 | 29,5 |
| Vías pecuarias | 2.378 | 30,7 |
| Hábitats de interés comunitario prioritarios | 16.523 | 39,9 |
| Cauces (25 m) y láminas de agua | 2.380 | 40,4 |
| Suelo urbano y urbanizable; núcleos + 500 m | 21.456 | 52,1 |
| Carreteras + 50 m | 6.157 | 54,5 |
| Pendiente > 10 % | 44.743 | 68,6 |

Las superficies se solapan, por eso no suman el total. El hábitat prioritario dominante es el **1520\***
(vegetación gipsícola ibérica), propio de los yesos del sureste madrileño.

## 2. Aptitud del suelo libre

Cada criterio se puntúa de 0 a 1 y se combina en una suma ponderada:

| Criterio | Peso | Puntuación |
|---|---:|---|
| Distancia a una subestación ≥ 220 kV | 0,30 | 1 a menos de 3 km; 0 desde 20 km |
| Hábitat de interés comunitario no prioritario | 0,20 | 0 dentro; 1 fuera |
| Pendiente | 0,15 | 1 hasta 3 %; 0 al 10 % |
| Suelo no urbanizable protegido por el planeamiento | 0,15 | 0,2 dentro; 1 fuera |
| Distancia a Red Natura 2000 | 0,10 | 0 en el límite; 1 desde 2 km |
| Distancia a núcleos de población | 0,10 | 0 a 500 m; 1 desde 2 km |

Las zonas candidatas son áreas continuas de al menos 100 ha con aptitud ≥ 0,70. Las diez primeras:

| Zona | Municipio principal | ha | Aptitud | Distancia mínima a subestación (km) |
|---:|---|---:|---:|---:|
| 1 | Perales de Tajuña | 480 | 0,93 | 0,8 |
| 2 | Morata de Tajuña | 172 | 0,92 | 1,7 |
| 3 | Morata de Tajuña | 247 | 0,91 | 3,4 |
| 4 | Morata de Tajuña | 267 | 0,90 | 0,2 |
| 5 | Morata de Tajuña | 169 | 0,89 | 4,1 |
| 6 | Morata de Tajuña | 117 | 0,84 | 5,0 |
| 7 | Perales de Tajuña | 555 | 0,84 | 6,4 |
| 8 | Fuentidueña de Tajo | 366 | 0,83 | 4,5 |
| 9 | Fuentidueña de Tajo | 424 | 0,82 | 6,4 |
| 10 | Chinchón | 310 | 0,81 | 9,9 |

Tabla completa: [`candidatas.csv`](resultados/candidatas.csv).

## 3. ¿Y si los pesos fueran otros?

![Sensibilidad](figuras/3_sensibilidad.png)

Los pesos son una decisión del analista, así que se probaron 2.000 combinaciones en cada escenario:

- **Pesos ±50 %:** las zonas 1 a 5 siguen entre las cinco primeras en el 97–100 % de los sorteos.
- **Pesos totalmente al azar:** solo en el 33–66 %.
- **Quitando un criterio por vez:** sin la distancia a la red, las cinco primeras pasan a ser las zonas
  26, 25, 20, 19 y 10 (Colmenar de Oreja, Villarejo de Salvanés, Villaconejos y Chinchón).

## 4. Contraste con la referencia oficial y con proyectos reales

- **[Zonificación ambiental del MITECO (2024)](https://www.miteco.gob.es/es/calidad-y-evaluacion-ambiental/temas/evaluacion-ambiental/zonificacion_ambiental_energias_renovables.html).**
  El 95 % de la superficie candidata está en la clase de sensibilidad más baja. Las exclusiones cubren
  el 95,5 % de lo que el MITECO clasifica como sensibilidad máxima. Es una **prueba de coherencia, no una
  validación independiente**: los dos análisis comparten criterios, como Red Natura 2000.
- **Dos zonas en conflicto.** El MITECO clasifica como sensibilidad máxima o muy alta el 74 % de la zona
  23 y el 27 % de la 24 (Chinchón). Habría que descartarlas o estudiarlas a fondo.
- **Tamaño.** Un proyecto real de 60 MWp tramitado para conectarse en Morata
  ([BOE-B-2021-19990](https://www.boe.es/boe/dias/2021/04/24/pdfs/BOE-B-2021-19990.pdf)) ocupa 122 ha,
  unas 2 ha por MWp, igual que lo supuesto aquí.
- **Distancia.** Ese mismo proyecto prevé una línea compartida de 42 km. Estar lejos de la subestación
  encarece y añade impacto, pero no hace inviable una planta.

## Limitaciones

- **La capacidad de la red no está incluida.** Red Eléctrica dejó sin vigencia las capacidades de acceso
  de los nudos de transporte al aprobarse la planificación 2030 y prevé retomar el análisis de solicitudes el
  27 de enero de 2027 ([fuente](https://www.ree.es/es/clientes/generador/acceso-conexion/conoce-la-capacidad-de-acceso),
  consultada el 28/12/2026). Estar cerca de Morata no garantiza poder conectarse.
- **No se considera el uso del suelo** (olivar, viñedo, regadío), la propiedad ni el precio.
- **Las aves esteparias** solo entran de forma indirecta, por la distancia a Red Natura 2000. Un estudio real
  necesita censos de campo.
- **Las distancias son en línea recta** y no se evalúa el impacto de la línea de evacuación.
- Celdas de 25 m: sirve para comparar zonas, no para diseñar la planta. **No sustituye una evaluación de
  impacto ambiental.**

## Cómo reproducirlo

Requiere QGIS 3.44 (se usa su Python, con GDAL, numpy, scipy y matplotlib). En Windows, si QGIS está en
otra carpeta, hay que cambiar la ruta en `scripts/ejecutar_sin_qgis.bat`. Después, en orden:

```
cd scripts
.\ejecutar_sin_qgis.bat 01_descargar.py
```

| Script | Qué hace |
|---|---|
| `01_descargar.py` | Capas de la IDE de la Comunidad de Madrid (WFS) |
| `02_descargar_mdt_red.py` | MDT de 25 m (IGN), zonificación del MITECO y red eléctrica (OpenStreetMap) |
| `03_exclusiones.py` | Pendiente y 11 criterios de exclusión |
| `04_aptitud.py` | Aptitud multicriterio |
| `05_candidatas.py` | Zonas de al menos 100 ha y contraste con el MITECO |
| `06_sensibilidad.py` | Monte Carlo de los pesos |
| `07_figuras.py` | Mapas finales |
| `comun.py` | Grilla y funciones compartidas |

En `resultados/` están los ráster de 25 m (EPSG:25830), las zonas en GeoPackage y las tablas, listos para abrir en QGIS.

## Datos

IDE de la Comunidad de Madrid · Instituto Geográfico Nacional (MDT25) · MITECO (zonificación ambiental
para renovables, 2024) · © colaboradores de OpenStreetMap (ODbL). Los datos conservan la licencia de su
fuente; la licencia MIT se aplica solo al código.

---

**Javier Ignacio Martínez** · Ingeniero agrónomo · [GitHub](https://github.com/javiermartinezbosque-source)

Otros proyectos: [Agua después del fuego](https://github.com/javiermartinezbosque-source/agua-despues-del-fuego) ·
[LiDAR, bosque e incendio](https://github.com/javiermartinezbosque-source/lidar-bosque-incendio)
