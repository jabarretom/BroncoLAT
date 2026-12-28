# Kurimoto Navigator 0.10.10 — Multiplataforma

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25727770.svg)](https://doi.org/10.5281/zenodo.25727770)

**Extensión de 3D Slicer para investigación académica en navegación endoluminal virtual y trazado bronquial tomográfico. No validada para uso clínico. No utilizar para guiar biopsias, broncoscopias ni tratamientos.**

[Instalación](#instalación) · [Limitaciones](#limitaciones) · [Citación](#citación) · [Plan de validación](docs/VALIDATION.md)

![Kurimoto Navigator — esquema de luz bronquial](platforms/linux/share/Slicer-5.12/KurimotoNavigator-icon.png)

Kurimoto Navigator es una extensión independiente que permite estudiar la anatomía bronquial derivada de la tomografía computarizada (TC) y explorar ejes geométricos candidatos hacia una diana pulmonar marcada por el usuario. Genera localmente vistas endoluminales, esquemas sincronizados y revisión tomográfica multiplanar. Su nombre reconoce el método de trazado bronquial descrito por Noriaki Kurimoto y Katsuhiko Morita.

**Desarrollado por Jaime Alberto Barreto Menéndez, neumólogo intervencionista, Hospital Universitario de Santander, Bucaramanga, Colombia.** La afiliación profesional no implica aval institucional. El proyecto tampoco está afiliado ni avalado por los autores del libro, su editorial o el proyecto 3D Slicer.

## Descargas

**[Descargar Kurimoto Navigator 0.10.10 (ZIP único)](https://github.com/jabarretom/SlicerKurimotoNavigator/releases/download/v0.10.10/34645-win-amd64-KurimotoNavigator-0.10.10-2026-12-27.zip)** · [Notas de la versión](https://github.com/jabarretom/SlicerKurimotoNavigator/releases/tag/v0.10.10)

Paquete original sin modificaciones, probado por el desarrollador en Ubuntu y Windows de 64 bits con 3D Slicer 5.12.4, revisión 34645. Aunque el nombre del archivo contiene `win`, el mismo paquete funcionó en ambos sistemas. macOS no ha sido evaluado.

SHA-256: `0a276a05b7a8a04adce5bc3f0b0f141d67c410f670d9a43b9a0d19f9f3e45997`.

La [versión histórica 0.9.0](https://github.com/jabarretom/SlicerKurimotoNavigator/releases/tag/v0.9.0) se conserva sin cambios.

## Instalación

1. Instala [3D Slicer](https://www.slicer.org/) 5.12.4 (revisión 34645, 64 bits).
2. Descarga el ZIP único de la versión 0.10.10, sin descomprimirlo.
3. Abre el gestor de extensiones de Slicer (**Extensions Manager → Install from file**), selecciona el paquete y reinicia Slicer.
4. Abre Kurimoto Navigator y comprueba que se muestra la versión 0.10.10.
5. Si es necesario, pulsa **Configurar motor IA (primera instalación)**. La configuración verifica y descarga dependencias y el modelo externo de segmentación en un directorio local privado. Puede requerir conexión a internet, espacio de almacenamiento y tiempo. Utiliza una cuenta normal, no de administrador o root.
6. Carga una TC de tórax de cortes finos, marca la diana, prepara la revisión local y ejecuta el análisis. Revisa la máscara y la geometría propuesta sobre la TC original antes de explorar el visor virtual y el atlas.
7. Si el navegador no se abre automáticamente, busca el archivo HTML de navegación dentro de la carpeta local de resultados.

Las instrucciones específicas se incluyen en el paquete. Si tienes una versión anterior instalada, guarda primero tus escenas y proyectos, desinstala solamente la extensión anterior y reinicia Slicer.

## Funcionalidades

- Marcación manual de la diana e inicialización traqueal opcional.
- Segmentación de la luz bronquial asistida por IA (modelo externo de TotalSegmentator/nnU-Net).
- Extracción experimental del eje y medición de la distancia a la diana.
- Reconstrucción endoluminal virtual de la luz predicha.
- Esquemas bronquiales sincronizados con las vistas, indicador del eje candidato y revisión tomográfica de estaciones.
- Pausa opcional en estaciones geométricas y anotaciones anatómicas locales.
- Navegación virtual restringida a la trayectoria candidata hacia la diana; trazador de cabeza roja y cola verde.
- Mapas general y lobar con rotación libre y revisión de estaciones.
- Asistente académico opcional con OpenAI, Claude, Gemini, DeepSeek, LM Studio y Ollama.
- Guardado, copia y reapertura de sesiones de investigación.
- Informe PDF con campos editables y espacio para firma digital.

## Limitaciones

La máscara predicha puede ser incompleta o incorrecta. La conectividad, identidad bronquial, orientación y proximidad de un eje a la diana no demuestran accesibilidad anatómica ni seguridad procedimental. El eje puede terminar antes de alcanzar la diana; el programa no reconstruye continuaciones no observadas. La punta roja representa un extremo estimado visible en la imagen, no necesariamente la lesión. Las vistas son superficies sintéticas, no imágenes endoscópicas reales. La máscara y la TC requieren revisión independiente. Esta versión es un prototipo de investigación, sin afirmaciones de rendimiento clínico. La instalación y compatibilidad pueden variar. Véase el [plan de validación](docs/VALIDATION.md).

## Privacidad y seguridad

El procesamiento está diseñado para ejecutarse localmente. La configuración inicial descarga dependencias y el modelo externo por internet. Las carpetas locales de casos contienen potencialmente datos clínicos sensibles. No compartas TC, DICOM, escenas, imágenes de pacientes, identificadores ni registros con información sensible en GitHub. Revisa cualquier registro antes de compartirlo. Si se activa un proveedor de IA remoto, este recibe el texto de la conversación y el contexto anatómico permitido; no introduzcas identificadores de pacientes ni datos clínicos sensibles. No se envían imágenes de TC ni los datos de identificación del PDF al asistente. Las claves API son personales y no deben publicarse.

## Organización del código

- El ZIP adjunto a la [versión 0.10.10](https://github.com/jabarretom/SlicerKurimotoNavigator/releases/tag/v0.10.10) contiene el código de la versión aprobada.
- [Código de la versión 0.10.10 extraído del ZIP](https://github.com/jabarretom/SlicerKurimotoNavigator/tree/dac2f592e9e7ccba835347daf39a12092efd59bd/source-upload/kurimoto-0.10.10). Los archivos de código fuente automáticos de la etiqueta de GitHub corresponden a su commit histórico; para instalar, utiliza el ZIP único de la versión o el depositado en Zenodo.
- `platforms/linux/`, `platforms/windows/` e `installers/` conservan la distribución histórica 0.9.0.
- `docs/` contiene las referencias y el plan de validación.

Esta distribución no constituye una extensión certificada ni publicada en el catálogo oficial de 3D Slicer.

## Citación

Si utilizas este software con fines de investigación, cita la versión 0.10.10 mediante su [publicación en GitHub](https://github.com/jabarretom/SlicerKurimotoNavigator/releases/tag/v0.10.10). El [DOI específico de la versión 0.10.10](https://doi.org/10.5281/zenodo.25727770) identifica el paquete archivado en Zenodo. DOI general del proyecto (todas las versiones): [10.5281/zenodo.25613291](https://doi.org/10.5281/zenodo.25613291).

Barreto Menéndez, J. A. (2026). *Kurimoto Navigator: software de navegación bronquial endoluminal virtual y trazado bronquial tomográfico* (versión 0.10.10) [Software]. Zenodo. https://doi.org/10.5281/zenodo.25727770

Cita también el método original y los proyectos externos pertinentes. Consulta las [referencias y dependencias](docs/REFERENCES.md).

## Comentarios y reporte de errores

Comunica problemas reproducibles, versión del sistema operativo y de Slicer, y mensajes de error sin datos sensibles. Utiliza ejemplos sintéticos cuando sea posible. La validación clínica y la utilización para decisiones asistenciales quedan fuera del alcance de esta versión.

## Citación histórica (0.9.0)

Barreto Menéndez, J. A. (2026). *Kurimoto Navigator: software de navegación bronquial endoluminal virtual y trazado bronquial tomográfico* (versión 0.9.0) [Software]. Zenodo. https://doi.org/10.5281/zenodo.25613292

## Contribuciones
Al enviar una contribución, usted declara que tiene derecho a hacerlo y autoriza a Jaime Alberto Barreto Menéndez, de forma gratuita, mundial e irrevocable, a usarla, modificarla, distribuirla y licenciarla, incluso comercialmente, como parte de Kurimoto Navigator. Usted conserva la autoría de su aporte.

## Contacto

Para consultas, sugerencias, colaboraciones o solicitudes de autorización
para uso comercial, puede comunicarse con el autor:

**Jaime Alberto Barreto Menéndez**

- WhatsApp: [+57 316 362 5862](https://wa.me/573163625862)
- Correo: [jaime.alberto.barreto.menendez@gmail.com](mailto:jaime.alberto.barreto.menendez@gmail.com)

Por favor, escriba en español. No envíe imágenes ni datos que permitan identificar pacientes.
