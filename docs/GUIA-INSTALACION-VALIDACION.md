# Guía de instalación y validación de BroncoLAT

**Versión de referencia:** 0.10.14  
**Plataformas:** Windows y Ubuntu/Linux 64 bits  
**Requisito:** 3D Slicer 5.12.4, revisión 34645

> BroncoLAT es software de investigación y docencia. No está validado para uso clínico y no debe utilizarse para guiar biopsias, broncoscopias, tratamientos ni decisiones asistenciales.

## 1. Descargar el paquete

Descarga el instalador correspondiente desde la [versión 0.10.14 en GitHub](https://github.com/jabarretom/BroncoLAT/releases/tag/v0.10.14) o desde el [registro de Zenodo](https://doi.org/10.5281/zenodo.25771944).

- **Windows:** archivo ZIP.
- **Ubuntu/Linux:** archivo TAR.GZ.

Comprueba la suma SHA-256 publicada antes de instalar si necesitas verificar la integridad del archivo.

## 2. Instalar la extensión

1. Instala 3D Slicer 5.12.4 (64 bits).
2. Abre Slicer.
3. Entra en **Extensions Manager → Install from file**.
4. Selecciona el paquete descargado sin descomprimirlo.
5. Reinicia Slicer cuando el gestor lo solicite.
6. Selecciona **BroncoLAT** en el menú de módulos.

No mezcles paquetes de versiones diferentes. Si existe una versión anterior, conserva primero tus escenas y sesiones; después instala la versión nueva y reinicia Slicer.

## 3. Primera configuración del motor IA

1. Carga una TC de tórax de cortes finos.
2. Selecciona la TC de referencia y marca la diana.
3. Pulsa **Configurar motor IA**.
4. Espera a que finalice la comprobación de dependencias y del modelo.
5. Ejecuta el análisis solamente cuando el estado indique que el motor está listo.

La primera configuración puede requerir conexión a internet, varios gigabytes de espacio y varios minutos. El motor y los modelos se guardan en una carpeta privada local del usuario. No cierres Slicer mientras se instalan o verifican las dependencias.

## 4. Flujo mínimo de validación

Realiza esta prueba con un caso de investigación sin datos identificativos:

1. Carga la TC y confirma que las tres vistas multiplanares se muestran correctamente.
2. Marca una diana dentro del parénquima pulmonar.
3. Ejecuta la preparación y el análisis de la vía aérea.
4. Confirma que aparece la máscara bronquial y que puede revisarse sobre la TC.
5. Abre la navegación endoluminal y verifica que la trayectoria propuesta tiene cabeza roja y cola verde.
6. Comprueba que el mapa general y el mapa lobar responden a la rotación y a la selección de puntos.
7. Genera un informe PDF de prueba y confirma que sus campos editables funcionan.
8. Guarda la sesión, ciérrala y utiliza **Reabrir sesión** para verificar la recuperación.

La prueba se considera satisfactoria si el programa completa el flujo sin errores, la máscara es revisable, la trayectoria se mantiene dentro de la vía aérea reconstruida y la sesión se puede recuperar.

## 5. Problemas frecuentes

- **El motor no está disponible:** vuelve a ejecutar **Configurar motor IA** y revisa el registro del motor.
- **El análisis parece detenido:** consulta el registro de segmentación antes de cerrar Slicer; la inferencia puede tardar varios minutos.
- **No aparece el mapa lobar:** confirma primero el territorio lobar y registra la posición anatómica antes de interpretar las divisiones.
- **El navegador no se abre:** busca navegacion.html dentro de la carpeta local de resultados y ábrelo con un navegador moderno.
- **La extensión no aparece en Slicer:** reinicia Slicer y confirma que instalaste el paquete correspondiente a tu sistema operativo.

Al reportar un error, incluye sistema operativo, versión de Slicer, versión de BroncoLAT y el mensaje del registro, pero elimina nombres, identificadores, DICOM y cualquier dato del paciente.

## 6. Privacidad

El procesamiento de imágenes es local. No subas TC, DICOM, escenas, capturas, informes ni registros con datos identificativos a GitHub, Zenodo o servicios externos. Si activas el asistente de IA remoto, envía únicamente preguntas académicas sin identificadores ni datos clínicos sensibles.

## 7. Citación

Barreto Menéndez, J. A. (2026). *BroncoLAT: software de broncoscopia virtual y navegación anatómica bronquial* (versión 0.10.14) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25771944
