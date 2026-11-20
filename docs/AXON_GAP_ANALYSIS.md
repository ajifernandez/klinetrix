# Pantallas de Medigest Axón — Brechas y MVPs para Telemed

> **Fecha:** 20 de noviembre de 2026
> **Propósito:** Identificar las pantallas y funcionalidades de Medigest Axón que nos faltan en Telemed y proponer MVPs implementables para empezar a captar clientes.

---

## 1. Pantallas de Medigest Axón

### 1.1 Pantalla "Resumen del Paciente"

**Qué es:** Vista central del paciente que muestra de un vistazo toda la información crítica antes de la consulta.

**Contenido:**
- Alergias (destacadas en rojo)
- Lista de problemas activos
- Resumen de antecedentes médicos
- Lista de visitas anteriores con su resumen
- Acceso rápido al resto de la información

**Telemed:** ❌ No tenemos esta pantalla. Nuestro `/doctor/patients/[id]` muestra el historial pero sin un resumen ejecutivo tipo "dashboard del paciente".

**MVP:** ✅ **Alta prioridad — Esfuerzo BAJO**
- Crear una vista de resumen del paciente con: alergias, problemas activos, últimas 5 visitas, medicaciones actuales.
- Se puede hacer con los datos que ya tenemos en `ClinicalRecord` y `Prescription`.
- Es la primera pantalla que ve el doctor al abrir un paciente — impacto directo en la experiencia de uso.

---

### 1.2 Pantalla de Visita Estructurada

**Qué es:** Formulario de consulta guiado por secciones: anamnesis, exploración física, exámenes complementarios, diagnóstico, tratamiento.

**Contenido:**
- Anamnesis (motivo de consulta, síntomas, duración)
- Exploración física (signos vitales, hallazgos)
- Exámenes complementarios (analíticas, pruebas)
- Diagnóstico (CIE-10)
- Tratamiento (medicación, recomendaciones)
- Plantillas de textos predefinidos que se intercalan
- Generación automática del informe clínico

**Telemed:** ⚠️ Parcial. Tenemos `ClinicalRecord` con campos SOAP (chief_complaint, background, assessment, plan) y plantillas, pero sin una pantalla de visita guiada paso a paso.

**MVP:** ✅ **Alta prioridad — Esfuerzo MEDIO**
- Mejorar `/doctor/consultations/[id]` para que sea un formulario estructurado por secciones.
- Añadir signos vitales (tensión, peso, temperatura, pulso, saturación).
- Integrar las plantillas existentes para autocompletar secciones.
- Generar informe PDF al finalizar la visita (ya tenemos `pdf_clinica.py`).

---

### 1.3 Módulos por Especialidad

**Qué es:** Protocolos clínicos específicos para cada especialidad médica. Axón incluye Medicina General y Pediatría en el básico; el resto se compra aparte (275€/especialidad).

**Especialidades de Axón:**
- Medicina General (incluido)
- Pediatría (incluido) — con curvas de crecimiento, test de Denver, calendario vacunal
- Ginecología y Obstetricia
- Rehabilitación
- Dental/Odontología
- Y más...

**Telemed:** ⚠️ Parcial. Tenemos plantillas genéricas pero no protocolos por especialidad.

**MVP:** ⚠️ **Media prioridad — Esfuerzo MEDIO**
- Crear 2-3 protocolos de especialidad como demo: Medicina General, Pediatría básica, y una especialidad más.
- Cada protocolo es un conjunto de plantillas predefinidas + campos específicos.
- **Ventaja competitiva:** Axón cobra 275€ por especialidad. Nosotros podemos incluir 3-4 gratis.

---

### 1.4 Agenda con Búsqueda de Huecos Libres

**Qué es:** Herramienta de gestión de citas con funciones avanzadas.

**Funciones de Axón:**
- Asignación automática de citas
- Duraciones diferentes por motivo de consulta
- **Búsqueda automática de huecos libres**
- Reasignación automática de citas
- Anulación de periodos
- Impresión de tickets (recordatorios)
- Listados de pacientes citados

**Telemed:** ⚠️ Parcial. Tenemos `/doctor/agenda` pero sin búsqueda de huecos libres ni duraciones por motivo.

**MVP:** ✅ **Alta prioridad — Esfuerzo BAJO-MEDIO**
- Añadir búsqueda de huecos libres en la agenda del doctor.
- Permitir duraciones diferentes por tipo de consulta (15 min revisión, 30 min primera visita, 60 min control).
- La reserva pública (`/booking`) ya crea citas — solo falta la búsqueda inteligente de huecos.

---

### 1.5 Facturación con Actos Médicos

**Qué es:** Gestión completa de facturación de pacientes privados y aseguradoras.

**Funciones de Axón:**
- Facturación de actos médicos (códigos CIE-10/CPCS)
- Envío directo a aseguradoras
- **Conciliación de actos médicos** (cruce entre lo facturado y lo pagado por la aseguradora)
- **Liquidación a profesionales** (cálculo de lo que se debe pagar a cada doctor)
- VeriFactu (envío a Agencia Tributaria)

**Telemed:** ⚠️ Parcial. Tenemos `Payment` model con Stripe, panel de ganancias del doctor, y billing SaaS. Pero sin:
- Catálogo de actos médicos con códigos
- Envío a aseguradoras
- Conciliación
- Liquidación a profesionales
- VeriFactu

**MVP:** ✅ **Alta prioridad — Esfuerzo MEDIO**
- **Catálogo de actos médicos:** Tabla de actos con código, descripción, precio. Asociar actos a consultas.
- **Factura por consulta:** Al completar una consulta, generar factura con los actos realizados.
- **Liquidación a profesionales:** Calcular cuánto le corresponde a cada doctor (ya tenemos los datos en `financial.py`).
- VeriFactu se puede posponer a fase 2 (requiere integración con AEAT).

---

### 1.6 Gestión de Aseguradoras

**Qué es:** Registro de aseguradoras del paciente y envío de actos médicos.

**Funciones de Axón:**
- Registro de aseguradoras (Sanitas, Adeslas, DKV, etc.)
- Envío de actos médicos a aseguradoras
- Seguimiento de autorizaciones

**Telemed:** ⚠️ Parcial. Tenemos el modelo `Insurance` con provider_name, policy_number, coverage_percentage, copay_amount — pero sin API ni vista para gestionarlo.

**MVP:** ✅ **Alta prioridad — Esfuerzo BAJO**
- Crear vista de gestión de seguros en el perfil del paciente.
- Permitir añadir/editar/eliminar seguros.
- Mostrar el seguro activo en la pantalla de resumen del paciente.
- El envío a aseguradoras se pospone (requiere integración con cada aseguradora).

---

### 1.7 Consentimientos Digitales

**Qué es:** Base de datos de consentimientos informados con firma digital del paciente.

**Funciones de Axón:**
- Integración con elconsentimiento.es (1.200+ procedimientos de 42 especialidades)
- Firma digital biométrica (VidSigner/Signaturit)
- RGPD certificado

**Telemed:** ⚠️ Parcial. Tenemos `PatientConsent` model con consent_type, version, text_hash, is_active, consented_at — pero sin vista ni flujo de firma.

**MVP:** ⚠️ **Media prioridad — Esfuerzo MEDIO**
- Crear vista de consentimientos en la consulta.
- Permitir al doctor seleccionar un consentimiento predefinido.
- El paciente firma en pantalla (canvas signature) o por código enviado por email/WhatsApp.
- Sin integración con elconsentimiento.es al principio — usar consentimientos genéricos.

---

### 1.8 Recetas Electrónicas

**Qué es:** Prescripción de medicamentos con formato legal.

**Funciones de Axón:**
- Recetas con código de barras
- Plataforma homologada por OMC
- Dispensación en farmacias

**Telemed:** ✅ Tenemos `Prescription` y `PrescriptionItem` models con API completa y generación de PDF.

**MVP:** ⚠️ **Media prioridad — Esfuerzo BAJO**
- Lo que falta es la **vista frontend** para crear recetas desde la consulta.
- Añadir código de barras al PDF de receta.
- La homologación OMC se pospone (requiere proceso administrativo).

---

### 1.9 Portal del Paciente (Red Sinapsis)

**Qué es:** Aplicación web donde el paciente puede ver su historia clínica, descargar informes, y comunicar con la clínica.

**Funciones de Axón:**
- Historia clínica compartida
- Intercambio de documentación
- Diferentes niveles de acceso

**Telemed:** ❌ No tenemos portal del paciente.

**MVP:** ⚠️ **Media prioridad — Esfuerzo ALTO**
- Versión mínima: página donde el paciente puede:
  - Ver sus citas próximas
  - Descargar informes de consultas pasadas
  - Ver sus recetas
  - Actualizar datos personales
- Sin chat ni historia clínica completa al principio.

---

### 1.10 Kiosko de Check-in/Check-out

**Qué es:** Pantalla en la sala de espera donde el paciente confirma su llegada.

**Funciones de Axón:**
- Kiosko físico o tablet en recepción
- Monitor de sala de espera

**Telemed:** ✅ Tenemos `waiting_room.py` API y `/waiting-room` frontend.

**MVP:** ✅ Ya implementado. Mejorar la UX si es necesario.

---

### 1.11 Recordatorios de Citas

**Qué es:** Envío automático de recordatorios antes de las citas.

**Funciones de Axón:**
- Gestión de avisos (canales no especificados)
- Impresión de tickets

**Telemed:** ⚠️ Parcial. Tenemos `whatsapp-reminder` como proyecto separado pero no integrado.

**MVP:** ✅ **Alta prioridad — Esfuerzo BAJO-MEDIO**
- Integrar `whatsapp-reminder` en el flujo de booking.
- Añadir recordatorio por email (más fácil, ya tenemos SendGrid).
- Configurable: 24h antes, 1h antes.

---

### 1.12 Imágenes de Radiología

**Qué es:** Almacenamiento y visualización de imágenes médicas dentro de la historia clínica.

**Telemed:** ❌ No implementado.

**MVP:** ❌ **Baja prioridad — Esfuerzo ALTO**
- Requiere almacenamiento de archivos grande y visor DICOM.
- Se pospone a fase posterior.

---

### 1.13 Subida de Documentos

**Qué es:** Adjuntar archivos (informes externos, analíticas, etc.) a la historia del paciente.

**Telemed:** ❌ No implementado.

**MVP:** ⚠️ **Media prioridad — Esfuerzo BAJO-MEDIO**
- Permitir subir PDFs e imágenes al expediente del paciente.
- Almacenar en S3 o disco local con referencia en BD.

---

## 2. Cuadro Comparativo Completo

| Pantalla/Función | Medigest Axón | Telemed | Brecha | Prioridad MVP | Esfuerzo |
|---|---|---|---|---|---|
| **Resumen del paciente** | ✅ | ❌ | FALTA | 🔴 Alta | Bajo |
| **Visita estructurada** | ✅ | ⚠️ Parcial | MEJORAR | 🔴 Alta | Medio |
| **Protocolos por especialidad** | ✅ (de pago) | ❌ | FALTA | 🟡 Media | Medio |
| **Agenda con huecos libres** | ✅ | ⚠️ Parcial | MEJORAR | 🔴 Alta | Bajo-Medio |
| **Actos médicos + facturación** | ✅ | ❌ | FALTA | 🔴 Alta | Medio |
| **Conciliación de actos** | ✅ | ❌ | FALTA | 🟡 Media | Alto |
| **Liquidación a profesionales** | ✅ | ⚠️ Parcial | MEJORAR | 🟡 Media | Bajo-Medio |
| **Gestión de aseguradoras** | ✅ | ⚠️ Modelo existe | MEJORAR | 🔴 Alta | Bajo |
| **VeriFactu** | ✅ | ❌ | FALTA | 🟡 Media | Medio |
| **Consentimientos digitales** | ✅ | ⚠️ Modelo existe | MEJORAR | 🟡 Media | Medio |
| **Recetas electrónicas** | ✅ | ⚠️ Backend existe | MEJORAR | 🟡 Media | Bajo |
| **Portal del paciente** | ⚠️ Producto aparte | ❌ | FALTA | 🟡 Media | Alto |
| **Kiosko check-in** | ✅ | ✅ | OK | ✅ | — |
| **Recordatorios citas** | ⚠️ Básico | ⚠️ WhatsApp separado | INTEGRAR | 🔴 Alta | Bajo-Medio |
| **Imágenes radiología** | ✅ | ❌ | FALTA | 🟢 Baja | Alto |
| **Subida documentos** | ✅ | ❌ | FALTA | 🟡 Media | Bajo-Medio |
| **Videoconsulta** | ⚠️ Complementario | ✅ Incluido | VENTAJA | ✅ | — |
| **Panel de ganancias** | ❌ | ✅ | VENTAJA | ✅ | — |
| **Multi-tenencia SaaS** | ❌ | ✅ | VENTAJA | ✅ | — |

---

## 3. MVPs Propuestos — Roadmap para Captar Clientes

### Fase 1: "Hacemos falta" (Semanas 1-4)

Estas funcionalidades son las que una clínica espera ver al entrar. Sin ellas, no cerramos ventas.

| # | MVP | Qué se implementa | Impacto en venta |
|---|---|---|---|
| **1** | **Resumen del paciente** | Dashboard con alergias, problemas, últimas visitas, medicaciones | 🔴 Crítico — es la primera impresión |
| **2** | **Recordatorios email + WhatsApp** | Integrar whatsapp-reminder + email SendGrid en booking | 🔴 Crítico — reduce no-shows 40% |
| **3** | **Agenda con huecos libres** | Búsqueda inteligente de slots disponibles en `/booking` | 🔴 Crítico — la reserva online debe funcionar bien |
| **4** | **Gestión de seguros** | Vista para añadir/editar seguros del paciente | 🔴 Crítico — las clínicas trabajan con aseguradoras |

**Resultado:** Una clínica puede empezar a trabajar con Telemed sin sentir que le falta algo esencial.

---

### Fase 2: "Competimos con Axón" (Semanas 5-8)

Estas funcionalidades nos ponen al nivel de Axón en lo básico.

| # | MVP | Qué se implementa | Impacto en venta |
|---|---|---|---|
| **5** | **Visita estructurada** | Formulario guiado: anamnesis, signos vitales, diagnóstico, tratamiento | 🟡 Alto — mejora la experiencia del doctor |
| **6** | **Actos médicos + facturación** | Catálogo de actos, asociar a consulta, generar factura | 🟡 Alto — las clínicas necesitan facturar |
| **7** | **Recetas con vista frontend** | UI para crear recetas desde la consulta + PDF con código de barras | 🟡 Alto — función diaria del doctor |
| **8** | **Liquidación a profesionales** | Calcular y mostrar cuánto le corresponde a cada doctor | 🟡 Medio — útil para clínicas multi-doctor |

**Resultado:** Podemos decir "tenemos lo que Axón tiene, pero más barato y con videoconsulta incluida".

---

### Fase 3: "Superamos a Axón" (Semanas 9-12)

Estas funcionalidades nos diferencian y nos hacen superiores.

| # | MVP | Qué se implementa | Impacto en venta |
|---|---|---|---|
| **9** | **Portal del paciente (básico)** | Citas próximas, informes descargables, recetas, datos personales | 🟡 Medio — mejora retención |
| **10** | **Consentimientos digitales** | Firma en pantalla + consentimientos predefinidos | 🟡 Medio — cumplimiento legal |
| **11** | **Protocolos por especialidad** | 3-4 protocolos incluidos (General, Pediatría, etc.) | 🟡 Medio — Axón cobra 275€/cada uno |
| **12** | **Subida de documentos** | Adjuntar PDFs/imágenes al expediente | 🟢 Bajo — útil pero no crítico |

**Resultado:** Ofrecemos más que Axón a un precio competitivo.

---

## 4. Argumentos de Venta frente a Axón

| Argumento | Evidencia |
|---|---|
| **"Videoconsulta incluida, no +300€/año"** | Axón cobra la videoconsulta como módulo complementario. |
| **"3 protocolos de especialidad incluidos, no +275€/cada uno"** | Axón cobra por especialidad. Nosotros incluimos General, Pediatría y una más. |
| **"Portal del paciente incluido, no producto aparte"** | Axón vende Red Sinapsis como producto separado. |
| **"Precio transparente: 79€/mes todo incluido"** | Axón no publica precios y el coste final se infla con módulos. |
| **"Panel de ganancias para cada doctor"** | Axón no tiene esta función. Útil para clínicas que reparten ingresos. |
| **"Recordatorios por WhatsApp incluidos"** | Axón tiene gestión básica de avisos. |
| **"Sin permanencia, cancela cuando quieras"** | Tendencia del mercado. Axón tiene licencia anual. |

---

## 5. Estimación de Esfuerzo Total

| Fase | Semanas | Features | Líneas de código estimadas |
|---|---|---|---|
| **Fase 1** | 1-4 | 4 MVPs | ~2.000-3.000 líneas |
| **Fase 2** | 5-8 | 4 MVPs | ~3.000-4.000 líneas |
| **Fase 3** | 9-12 | 4 MVPs | ~4.000-5.000 líneas |
| **Total** | ~12 semanas | 12 MVPs | ~9.000-12.000 líneas |

---

## 6. Conclusión

Medigest Axón tiene **13 pantallas/funcionalidades** que nosotros no tenemos o que están incompletas. De estas:

- **4 son críticas** para captar el primer cliente: resumen del paciente, recordatorios, agenda con huecos libres, gestión de seguros.
- **4 son altas** para competir: visita estructurada, actos médicos, recetas frontend, liquidación.
- **4 son medias** para diferenciar: portal paciente, consentimientos, protocolos especialidad, subida documentos.
- **1 es baja** para ahora: imágenes de radiología.

**Con las 4 funciones críticas (Fase 1), Telemed puede empezar a captar clientes.** El resto se va implementando iterativamente mientras se recopila feedback de las primeras clínicas piloto.
