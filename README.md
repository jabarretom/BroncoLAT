# BroncoLAT 0.10.14 — Multiplataforma

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25771944.svg)](https://doi.org/10.5281/zenodo.25771944)

**Broncoscopia virtual y navegación anatómica bronquial.** Extensión de 3D Slicer para investigación y docencia. No está validada para uso clínico; no utilizar para guiar biopsias, broncoscopias, tratamientos ni decisiones asistenciales.

[Instalación](#instalación) · [Funcionalidades](#funcionalidades) · [Limitaciones](#limitaciones) · [Citación](#citación)

![BroncoLAT — esquema de luz bronquial](platforms/linux/share/Slicer-5.12/BroncoLAT-icon.png)

BroncoLAT permite estudiar la anatomía bronquial derivada de la tomografía computarizada, reconstruir la vía aérea, explorar una trayectoria hacia una diana pulmonar y revisar la navegación endoluminal virtual de forma local.

**Desarrollado por Jaime Alberto Barreto Menéndez, neumólogo intervencionista, Hospital Universitario de Santander, Bucaramanga, Colombia.** La afiliación no implica aval institucional.

## Descargas

- [Windows — BroncoLAT 0.10.14](https://github.com/jabarretom/BroncoLAT/releases/download/v0.10.14/34645-win-amd64-BroncoLAT-0.10.14-2026-12-29.zip)
- [Ubuntu/Linux — BroncoLAT 0.10.14](https://github.com/jabarretom/BroncoLAT/releases/download/v0.10.14/34645-linux-amd64-BroncoLAT-0.10.14-2026-12-29.tar.gz)
- [Notas de la versión 0.10.14](https://github.com/jabarretom/BroncoLAT/releases/tag/v0.10.14)

SHA-256:

- Windows: 69455a79f3529c983111e35c8939a01a60277972c0eb0a211424d9da7f4be1c9
- Ubuntu/Linux: 6d35d77c42018f204d40b94dedd638c84996c5a3f704c6023d60696d9462b90a

## Instalación

1. Instala [3D Slicer 5.12.4](https://www.slicer.org/) (revisión 34645, 64 bits).
2. Descarga el paquete correspondiente a tu sistema operativo, sin descomprimirlo.
3. En Slicer abre **Extensions Manager → Install from file**, selecciona el paquete y reinicia Slicer.
4. Abre **BroncoLAT** y, en la primera instalación, ejecuta **Configurar motor IA**. La configuración verifica y descarga las dependencias y el modelo en una carpeta local privada.
5. Carga una TC de tórax, marca la diana, revisa la máscara y confirma la geometría antes de explorar la navegación virtual.

## Funcionalidades

- Marcación manual de la diana e inicio traqueal opcional.
- Segmentación asistida por IA de la luz bronquial.
- Reconstrucción endoluminal virtual y navegación restringida a la trayectoria candidata.
- Trazador de ruta con cabeza roja y cola verde.
- Mapas general y lobar con rotación libre y revisión tomográfica.
- Nomenclatura bronquial orientativa y atlas de estaciones.
- Guardado y recuperación de sesiones de investigación.
- Informe PDF con campos editables.
- Asistente académico opcional con proveedores de IA en línea y modelos locales compatibles.

## Limitaciones

La máscara, la conectividad, la identidad bronquial y la trayectoria propuesta pueden ser incompletas o incorrectas. Las vistas son superficies sintéticas y no imágenes endoscópicas reales. Esta versión es un prototipo de investigación y docencia, sin afirmaciones de rendimiento clínico.

El procesamiento de imágenes es local. Si se activa un proveedor remoto de IA, no introduzcas identificadores de pacientes ni datos clínicos sensibles.

## Citación

Barreto Menéndez, J. A. (2026). *BroncoLAT: software de broncoscopia virtual y navegación anatómica bronquial* (versión 0.10.14) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25771944

DOI permanente del proyecto (todas las versiones): https://doi.org/10.5281/zenodo.25613291

## Contacto

Jaime Alberto Barreto Menéndez  
Correo: jaime.alberto.barreto.menendez@gmail.com  
WhatsApp: +57 316 362 5862

Por favor, escriba en español. No envíe imágenes ni datos que permitan identificar pacientes.
