# ESTRATEGIA DE PRICING Y VENTAS B2B

**Fecha:** 1 de diciembre de 2026 (oferta de add-ons alineada con catálogo activo)

---

## 1. ANÁLISIS DE MERCADO

### Competidores en España/Latam

| Competidor | Modelo | Precio aproximado | Target |
|------------|--------|-------------------|--------|
| **Medigest Axon** | Cloud/On-premise | Sin tarifa pública verificada. Referencia aportada por el usuario: 70€ por el primer puesto + 32€ por puesto adicional; confirmar oferta vigente. | Clínicas y hospitales |
| Clinicly | SaaS | 49-199€/mes | Clínicas pequeñas-medias |
| Medesky | SaaS | 39-149€/mes | Médicos individuales y clínicas |
| Sanitas Gestión | On-premise/SaaS | 150-500€/mes | Clínicas medianas-grandes |
| Doctoralia Profesionales | Marketplace + SaaS | Gratuito (visibilidad) + premium | Médicos individuales |
| Clinicasa | SaaS | 29-99€/mes | Clínicas pequeñas |

### ⚔️ Comparación directa: Telemed vs competencia principal

**⚠️ Dato clave:** Axon no publica una tarifa comparable verificable en esta auditoría. Para los ejemplos siguientes se usa únicamente como hipótesis comercial la referencia aportada por el usuario: 70€ por un puesto y 32€ por cada puesto adicional; solicitar cotización escrita antes de usarla en ventas.

**Competidores con precios públicos en 2026:**

| Competidor | Precio desde | Modelo | Target |
|------------|-------------|--------|--------|
| **Qclinicas Cloud** | 12,90€/mes | Por profesional (+9,90€/mes extra) | Fisio, podología, nutrición |
| **Cita.iO** | 19€/mes | Por profesional | Clínicas pequeñas, agenda + recordatorios |
| **Nubimed** | 27,40€/mes | Por profesional (+2,40€/mes extra) | Clínicas pequeñas-medias |
| **Clinic Cloud** | 29€/mes | Plan fijo (Mini/Pro/Max) | Clínicas pequeñas-medias |
| **DriCloud** | 42€/mes | Plan fijo (4 niveles) | Centros médicos |
| **Agendapro** | 39€/mes | Por profesional | Clínicas medianas |
| **Doctoralia Pro** | No publicado | Presupuesto a medida | Clínicas con volumen |
| **Axon** | No publicado | Presupuesto a medida | Clínicas y hospitales |

**Modelo híbrido de Telemed:** cuota fija por clínica que incluye un número de **puestos simultáneos contratados** y cuentas de **profesionales nominativos**. Se factura un extra mensual por cada puesto o profesional sobre el paquete. No se comparten credenciales: cada persona mantiene su usuario y trazabilidad. Los puestos se configuran contractualmente por superadmin; el producto todavía no limita técnicamente las sesiones concurrentes.

| Característica | **Telemed** | **Axon** | **Clinic Cloud** | **Nubimed** |
|---------------|-------------|----------|------------------|-------------|
| **Precio base** | 29€/mes (Starter, 1 puesto + 2 profesionales) | Cotización; referencia del usuario | 29€/mes (Mini) | 27,40€/mes (Lite) |
| **Precio para 3 doctores / 2 puestos** | **52€/mes** (Starter + 1 profesional y 1 puesto extra), o 59€ Professional | 102€ según referencia aportada (2 puestos) | 49€/mes (alcance publicado por verificar) | 32,20€/mes estimados (alcance por verificar) |
| **Videoconsulta** | Add-on disponible (35€/mes; 600 min) | Oferta actual por verificar | Oferta/plan por verificar | Oferta/plan por verificar |
| **Trazabilidad de acciones** | Registro de acciones concretas; cobertura parcial a validar | No verificado | No verificado | No verificado |
| **Portal del paciente** | Add-on (39€/mes) | No verificado | No verificado | No verificado |
| **Reserva online** | Add-on (19€/mes) | No verificado | Publicado; alcance por verificar | No verificado |
| **Recordatorios WhatsApp** | Add-on (29€/mes + 0,06€/mensaje extra) | No verificado | No verificado | No verificado |
| **Consentimiento RGPD** | Flujo de consentimiento con timestamp | No verificado | No verificado | No verificado |
| **Cifrado en reposo** | Campos sensibles cifrados con Fernet; no anunciar AES-256 sin validación específica | No verificado | No verificado | No verificado |
| **Trial sin tarjeta** | 14 días | Condiciones por verificar | Condiciones por verificar | Condiciones por verificar |
| **Self-service / exportación** | Cambio de plan, add-ons y funciones de exportación | No verificado | No verificado | No verificado |
| **Status page / soporte** | Status page pública y tickets integrados | No verificado | No verificado | No verificado |
| **VeriFactu/TicketBAI** | Cumplimiento legal no acreditado por esta auditoría; no usar como claim | Requisitos por verificar | Oferta por verificar | Oferta por verificar |
| **Migración de datos** | Importación de pacientes y consultas CSV; alcance limitado | Oferta por verificar | Oferta por verificar | Oferta por verificar |
| **Export de datos** | ZIP de datos y export FHIR disponible; revisar alcance | Oferta por verificar | Oferta por verificar | Oferta por verificar |

La tabla no sustituye una prueba de producto ni una cotización comparable. Las funciones de terceros se marcan como no verificadas cuando no existe evidencia directa de esta auditoría.

#### Ventajas competitivas clave de Telemed

1. **Identidad por profesional y trazabilidad** — Telemed registra acciones clínicas concretas asociadas a cuentas individuales. La cobertura no debe describirse como un registro exhaustivo de todo acceso hasta auditar cada endpoint; tampoco se debe afirmar que un producto rival carece de logs sin una prueba directa.

2. **Modelo modular — pagas solo lo que usas** — Reserva online, portal y recordatorios son add-ons opcionales; el pack de autoservicio suma 58€/mes. La videoconsulta no está disponible en venta/trial hasta completar pruebas externas.

3. **Sin inversión en servidor propio** — Telemed se ofrece como SaaS; comparar el coste total y condiciones de cada oferta, no solo el precio de licencia.

4. **Prueba de 14 días sin tarjeta** — permite validar el flujo con usuarios propios antes de comprometerse.

5. **Transparencia operativa** — status page pública, soporte integrado y exportación de datos; verificar el alcance de exportación que necesita cada clínica.

6. **Precios predecibles** — A diferencia de Axon (presupuesto a medida), Telemed tiene precios fijos y transparentes. El cliente sabe exactamente cuánto paga cada mes.

### Posicionamiento actual de Telemed

**Ventajas competitivas (vs Axon y el mercado):**
- ✅ **Identidad y trazabilidad de acciones clínicas** — valor de control operativo; no presentarlo como certificación ni como obligación legal específica.
- ✅ **Modelo modular** — Reserva, portal y recordatorios son add-ons publicados; videoconsulta queda aplazada hasta validar su operación externa.
- ✅ **Precios transparentes** — El catálogo público carga las tarifas desde backend; acuerdos personalizados se confirman antes de contratar.
- ✅ **Trial de 14 días sin tarjeta** — incluye sin coste solo los add-ons publicados; al final se requiere contratación explícita.
- ✅ **Transparencia total** — status page pública, soporte integrado, export de datos.
- Multi-tenant con aislamiento real
- Cifrado de campos sensibles con Fernet (sin claim AES-256 específico)
- Facturación de clínica y Stripe; VeriFactu/TicketBAI requiere validación externa antes de prometer cumplimiento
- Consentimiento RGPD explícito (P2-24)
- Firma electrónica en desarrollo; no disponible ni comercializada

**Desventajas:**
- Sin marca reconocida (Axon lleva 30+ años en el mercado)
- Sin testimonios reales ni casos de éxito (hay placeholders)
- ⚠️ **Los puestos se facturan pero no se limitan técnicamente** — superadmin configura puestos pactados; falta control de sesiones simultáneas.
- ⚠️ **Precios y alcance de competidores deben confirmarse** antes de usar la comparativa en ventas.
- ✅ Soporte visible → RESUELTO (P2-14, sección de contacto en landing + P2-22 panel de soporte integrado)
- ✅ Plan Free → RESUELTO (P1-5, trial de 14 días con Professional)

---

## 2. PROPUESTA DE TIERS (PLANES)

### Tarifa híbrida v2: puestos simultáneos + cuentas nominativas

**Principios de cobro y operación:**
- El plan incluye un número contratado de puestos simultáneos y de profesionales clínicos nominativos. Un puesto es una licencia de concurrencia, no necesariamente un ordenador físico.
- Cada profesional usa sus propias credenciales; compartir cuentas está prohibido para conservar la trazabilidad.
- El número de puestos se configura en la ficha de la clínica por superadmin y se factura contractualmente. El producto no mide ni bloquea todavía las sesiones simultáneas; no prometer control técnico de concurrencia.
- El propietario y 2 usuarios administrativos están incluidos; cada administrativo adicional cuesta 5€/mes. Pacientes y consultas no tienen límite por plan.
- Importes mensuales en euros, antes de IVA. No se anuncia descuento anual: no está implementado como modalidad de facturación.

| Plan | Base/mes | Puestos incluidos | Profesionales nominativos incluidos | Puesto adicional/mes | Profesional adicional/mes | Almacenamiento |
|------|---------:|------------------:|------------------------------------:|---------------------:|--------------------------:|--------------:|
| **Starter** | 29€ | 1 | 2 | 15€ | 8€ | 10 GB |
| **Professional** | 59€ | 3 | 6 | 14€ | 6€ | 50 GB |
| **Business** | 119€ | 6 | 12 | 13€ | 5€ | 200 GB |

La tarifa mensual se calcula como: `base del plan + profesionales clínicos excedentes × precio por profesional + puestos contratados excedentes × precio por puesto + administrativos excedentes × 5€ + add-ons contratados + consumo medido - descuentos`.

**Ejemplos comparables:**
- 3 profesionales y 2 puestos: Starter = 29€ + 1×8€ + 1×15€ = **52€/mes**. Professional cuesta 59€ e incluye hasta 6 profesionales y 3 puestos; para una clínica que prevé crecer, la diferencia compra capacidad de reserva.
- 15 profesionales y 8 puestos: Business = 119€ + 3×5€ + 2×13€ = **160€/mes**.
- Con la referencia aportada para Axon, 8 puestos serían 70€ + 7×32€ = 294€/mes; frente a Telemed 160€, diferencia orientativa de 134€/mes. No usar como claim hasta verificar una oferta escrita equivalente (mismo alcance, IVA, soporte, módulos y permanencia).

**Add-ons: precios actuales del catálogo backend** (variables por clínica solo mediante acuerdo superadmin):

| Add-on | Precio configurado | Estado/alcance |
|--------|-------------------:|----------------|
| Reserva online | 19€/mes | Publicado |
| Sala de espera virtual | 19€/mes | Publicado; la estimación de espera es orientativa |
| Portal del paciente | 39€/mes | Publicado |
| Recordatorios WhatsApp | 29€/mes + 300 mensajes; 0,06€/mensaje extra | Publicado; automatización WhatsApp Web, no API oficial de Meta |
| Resultados de laboratorio | 49€/mes | Carga manual/API; no hay conectores preconfigurados |
| Adjuntos de imagen clínica | 59€/mes | PNG/JPG/WebP hasta 4 MB; no es PACS/DICOM |
| Calendario iCal privado | 9€/mes por clínica | Feed unidireccional; tarifa plana, no por usuario |
| Exportación FHIR R4 | 49€/mes | Exportación unidireccional; receptor no validado |
| Videoconsulta | Sin oferta activa | No disponible en venta/trial hasta validar audio, vídeo y reconexión desde redes externas |
| Firma electrónica | Sin oferta activa | En desarrollo; no prometer validez legal |

No se ofrece pasarela de conexión directa con aseguradoras ni hardware/tabletas de firma. La facturación al paciente es funcionalidad base, no un add-on. Los precios de catálogo se cargan desde API; pueden variar por acuerdos superadmin y no sustituyen una oferta contractual.

**Paquetes de entrada:** reserva online + portal = **58€/mes** (suma de las dos tarifas, sin descuento); WhatsApp se contrata aparte con 300 mensajes incluidos y exceso transparente. No anunciar un paquete de teleconsulta hasta validar llamadas externas. Durante 14 días, solo los complementos publicados se prueban sin coste; al acabar, se requiere contratación explícita.

**Puesta en marcha asistida:** ofrecer cotización de pago único tras revisar un CSV de pacientes/consultas. No venderlo como migración completa: el importador no cubre historia clínica universal, adjuntos ni conectores de terceros.

### Por qué puede ganar la tarifa híbrida

- **Un solo médico:** Starter a 29€ y prueba de 14 días reducen la barrera de entrada.
- **Equipo pequeño:** una clínica de tres profesionales que comparte dos puestos paga 52€ en Starter o 59€ en Professional; evita cobrar como si necesitara tres puestos.
- **Equipo rotativo:** el precio no crece uno a uno por cada médico cuando muchos comparten pocos accesos, pero mantiene una cuenta individual por profesional.
- **Upsell modular:** reserva, portal y mensajería se compran cuando aportan valor, no se fuerzan dentro de la cuota base. La videoconsulta sigue fuera de venta.
- **Transparencia:** el resumen y las facturas deben separar cuota, puestos extra, profesionales extra, administrativos y add-ons.

La comparación con competidores debe normalizar profesionales nominativos, concurrencia, add-ons, impuestos, migración y soporte. Los precios de terceros anotados arriba son referencias recopiladas previamente, no ofertas verificadas en esta implementación.

---

## 3. ADD-ONS DE ALTO MARGEN

### Add-ons recomendados (priorizados por ARPU)

| Add-on | Precio seed actual | Modelo | Estado / coste por validar |
|--------|--------------------:|--------|---------------------------|
| WhatsApp reminders | 29€/mes + 0,06€/mensaje extra | Metered | Verificar coste real del proveedor y operación |
| Videoconsulta | Sin oferta activa | Metered cuando se publique | No contratar/probar hasta completar validación externa |
| Portal paciente | 39€/mes | Flat | Disponible |
| Reserva online | 19€/mes | Flat | Disponible |
| Resultados de laboratorio | 49€/mes | Flat | Carga manual/API, sin conectores; delimitar soporte |
| Adjuntos de imagen clínica | 59€/mes | Flat | No es PACS ni DICOM; revisar almacenamiento |
| Calendario iCal privado | 9€/mes por clínica | Flat | Feed unidireccional |
| Exportación FHIR R4 | 49€/mes | Flat | Export unidireccional; no prometer compatibilidad regional |
| Firma electrónica | Sin oferta activa | — | En desarrollo y sujeta a revisión jurídica |

### Estrategia de add-ons

1. **Pack Autoservicio del paciente** — Reserva online + portal, 58€/mes de tarifa de catálogo antes de IVA; no afirmar descuento, pues es la suma de las tarifas individuales.
2. **WhatsApp como upsell sujeto a coste real** — 29€/mes con 300 mensajes incluidos y 0,06€/extra; explicar el vínculo QR y que usa automatización WhatsApp Web, no API oficial Meta.
3. **No vender videoconsulta todavía** — el código existe, pero el add-on permanece no publicado hasta probar una llamada externa completa.
4. **No usar VeriFactu como claim** hasta validar alcance técnico, legal y certificación aplicable.
5. **Trial de add-ons** — El superadmin puede conceder 14 días solo a complementos activos/publicados. Durante trial global se incluyen esos mismos productos, sin coste; al final se desactivan salvo contratación.
6. **No empaquetar conectores inexistentes** — No ofrecer pasarela de aseguradoras, tableta de firma, conectores de laboratorio ni integración bidireccional de calendario como si existieran.
7. **Pagos de pacientes y bonos** — No venderlos como add-on hasta reactivar y validar el procesamiento de pagos en un entorno autorizado; pagos externos están desactivados en esta beta.

---

## 4. ARGUMENTOS DE VENTA PARA PYMES MÉDICAS

### Para el propietario de clínica

| Objeción | Argumento |
|----------|-----------|
| "Ya usamos Axon" | "Comparemos una cotización con el mismo número de puestos, profesionales, soporte y módulos. En Telemed cada profesional conserva su cuenta, y la tarifa combina puestos simultáneos con cuentas nominativas." |
| "Ya usamos otro software" | "Podemos revisar un CSV de pacientes y consultas y cotizar una puesta en marcha asistida. No es una migración completa de historias clínicas. El portal está disponible como complemento; la videoconsulta aún no se ofrece." |
| "Es caro" | "Elige el paquete según concurrencia y profesionales: por ejemplo, 3 profesionales y 2 puestos cuestan 52€/mes en Starter o 59€ en Professional. Add-ons e IVA se muestran aparte." |
| "¿Tenéis videoconsulta?" | "La integración técnica existe, pero no la ofrecemos todavía: primero validaremos la calidad desde redes externas." |
| "¿Y mis datos?" | "Te enseñamos los controles de acceso, el registro de acciones disponible y las opciones de exportación; revisa también el acuerdo de tratamiento, retención y ubicación de servicios." |
| "¿Qué pasa si dejáis de existir?" | "Telemed dispone de exportaciones ZIP/FHIR; confirmaremos qué categorías y formatos cubren tu caso antes del contrato." |
| "¿Por qué elegir un proveedor nuevo?" | "Te damos una prueba de 14 días y una demo con tu flujo para que evalúes la experiencia, el soporte y la migración antes de decidir." |

### Para el médico especialista

| Objeción | Argumento |
|----------|-----------|
| "No quiero aprender otro sistema" | "Interfaz simple. Si sabes usar un email, sabes usar Telemed. Y tenemos templates para que no escribas lo mismo cada vez." |
| "Las recetas las hago en papel" | "Podemos mostrarte los documentos de receta disponibles en la demo. No prometemos receta electrónica homologada ni integración con un servicio oficial." |
| "Mi clínica ya tiene software" | "Antes de ofrecer una integración, confirmaremos qué conexión existe. También puedes probar Telemed con sus funciones clínicas y exportaciones disponibles." |

### Para el administrativo/recepción

| Objeción | Argumento |
|----------|-----------|
| "La agenda actual me va bien" | "Con Telemed, los pacientes pueden reservar online 24/7. Tú solo gestionas los casos especiales." |
| "Los recordatorios los hago por teléfono" | "Puedes empezar con recordatorios disponibles y probar WhatsApp como add-on; mediremos el efecto en tu clínica sin prometer porcentajes no validados." |

---

## 5. ESTRATEGIA COMERCIAL

### Canal de adquisición

| Canal | Estrategia | Coste estimado |
|-------|-----------|----------------|
| **Inbound (landing + SEO)** | Landing optimizada + blog de contenido médico | Bajo (tiempo de desarrollo) |
| **Direct sales** | Contactar clínicas directamente (LinkedIn, teléfono) | Medio (tiempo comercial) |
| **Referencias** | Programa de referral: 1 mes gratis por clínica referida | Bajo |
| **Colaboraciones** | Partnerships con colegios de médicos | Medio |
| **Google Ads** | Keywords: "software gestión clínica", "telemedicina clínica" | Alto (CPA ~50-100€) |

### Funnel de conversión propuesto

```
Landing page → Trial 14 días (sin tarjeta) → Onboarding email → 
Demo guiada (opcional) → Añadir tarjeta → Plan Professional → 
Add-ons (WhatsApp, etc.)
```

### Métricas clave

| Métrica | Hipótesis inicial | Actual |
|---------|-------------------|--------|
| Visitas → Trial | Definir tras 100 visitas calificadas | N/A (sin tracking) |
| Trial → Pago | Medir cohortes antes de fijar objetivo | N/A |
| CAC (Customer Acquisition Cost) | Calcular por canal, no fijar sin datos | N/A |
| LTV (Lifetime Value) | Medir retención y margen real | N/A |
| Churn mensual | Establecer objetivo tras primeros 3 meses | N/A |
| ARPU por clínica | Base 29/59/119€ + extras/add-ons | N/A |

---

## 6. RECOMENDACIONES PRIORITARIAS

### P0 — Antes de vender ✅ COMPLETADO

1. ✅ **Arreglar la landing page** — P0-1: Rediseñada con copywriting orientado a dolor
2. ✅ **Configurar Stripe test mode** — P0-2: Tarjeta 4242 sin redirigir
3. ✅ **Crear seed de datos comercial** — P0-3: 5 pacientes estrella con historias completas
4. ✅ **Configurar email para demos** — P0-4: Panel de emails pendientes en admin

### P1 — Primeras ventas ✅ COMPLETADO

5. ✅ **Implementar trial de 14 días** — P1-5: Signup con Professional en trial
6. ✅ **Self-service plan upgrade** — P1-4: Con prorate automático
7. ✅ **Tabla de precios en landing** — P0-1/P2-29: 3 planes híbridos, sin descuento anual no implementado
8. ✅ **Webhook de Stripe** — P1-2: 5 handlers con idempotencia en RedisStore (P2-9)

### P2 — Escalar ✅ COMPLETADO

9. ✅ **Dashboard de analytics** — P2-7: 5 métricas clave con gráfico de tendencia
10. ✅ **Pasarela de pago para pacientes** — P2-6: Stripe Payment Links
11. ✅ **Sincronizar precios DB con landing** — P2-8: Precios coherentes
12. ✅ **Redis para multi-replica** — P2-9: Rate limiting, tokens, idempotencia compartidos
13. ✅ **Catálogo de add-ons completo** — P2-10: Routers dedicados para calendar_sync y fhir_export con gating a nivel de router
14. ✅ **Protección anti-bot en signup** — P2-11: Cloudflare Turnstile invisible con fallback
15. ✅ **Emails de recordatorio de trial** — P2-12: Automáticos a los días 10, 12 y 14
16. ✅ **Transparencia de consumo en UI** — P2-13: Barras de progreso y overage en /admin/subscription
17. ✅ **Soporte visible en landing** — P2-14: Email, teléfono y chat en vivo
18. ✅ **Importación CSV de datos** — P2-15: Pacientes y consultas con plantillas
19. ✅ **Documentación de onboarding** — P2-16: Guía de 10 pasos
20. ✅ **Modo oscuro** — P2-19: Toggle en header, todos los componentes UI con variantes oscuras
21. ✅ **Add-ons en trial** — P2-20 actualizado: acceso solo a complementos activos y publicados, sin cargos de exceso durante la prueba
22. ✅ **Templates de emails profesionales** — P2-21: 10 templates con branding, tablas HTML, botones CTA, footer RGPD
23. ✅ **Panel de soporte integrado** — P2-22: sistema de tickets con categorías, prioridades, estados, mensajes y panel de gestión
24. ✅ **Audit log mejorado** — P2-23: filtros por acción/recurso/fecha en API, UI modernizada con stats y filtros dinámicos
25. ✅ **Consentimiento explícito** — P2-24: validación obligatoria antes de crear historia clínica + endpoint de verificación
26. ✅ **Trial individual por add-on** — P2-25: activar durante 14 días solo un add-on publicado desde el superadmin, con badge de días restantes y botón de revocar
27. ✅ **Datos fiscales obligatorios** — P2-26: panel de datos fiscales en /superadmin/clinics/{id} con validación antes de upgrade a plan de pago (superadmin y self-service)
28. ✅ **Status page pública** — P2-27: página /status con estado en tiempo real de 6 servicios, historial de incidencias, uptime 30 días y panel de gestión en /superadmin/status
29. ✅ **Páginas legales públicas** — P2-28: /privacidad (9 secciones RGPD) y /terminos (14 secciones) accesibles desde el footer
30. ✅ **Registro DPO (Art. 30 RGPD)** — P2-28: modelo + API CRUD + panel /superadmin/dpo-register con estadísticas y revisión anual
31. ✅ **Tarifa híbrida por concurrencia y profesional** — P2-29: 29/59/119€, puestos y cuentas nominativas incluidos, extras desglosados, conservación de condiciones existentes

### P2/P3 — Siguientes pasos

- **Programa de referral** — incentivar a clientes satisfechos con meses gratis por cada clínica referida
- **Blog + SEO** — contenido para inbound orgánico (ej. /blog, /features/videoconsulta)
- **API pública** — para integraciones con farmacias, laboratorios y otros sistemas
- **Retry con backoff exponencial** — mejorar el sistema de reintento de pagos (1d, 3d, 7d, 14d)
- **Backups automáticos de PostgreSQL** — pg_dump diario con retención configurable
- **Stripe Tax** — cálculo automático de IVA por país

---

## 8. POSICIONAMIENTO ESTRATÉGICO (MENSAJE CLAVE PARA VENTAS)

### El pitch en 30 segundos

> "Telemed combina una cuota por clínica con los puestos de acceso simultáneo y las cuentas profesionales que realmente necesita tu equipo. Por ejemplo, tres profesionales y dos puestos cuestan 52€ al mes en Starter, antes de IVA; cada profesional conserva su propio usuario. Video y portal se añaden solo si te aportan valor. Puedes probarlo durante 14 días sin tarjeta."

### Los 3 pilares del posicionamiento

1. **Precio alineado al uso previsto** — el plan incluye puestos simultáneos y usuarios clínicos nominativos; los extras tienen precio por unidad visible. Puestos se acuerdan contractualmente y todavía no se controlan automáticamente.

2. **Identidad profesional y trazabilidad** — cada profesional utiliza su propia cuenta; Telemed registra algunas acciones clínicas. No presentarlo como cobertura completa, certificación RGPD ni ventaja frente a competidores sin pruebas comparativas.

3. **Modularidad sin paquetes forzados** — video, portal y mensajería son opcionales; se presenta su precio real por separado y se valida el coste final con impuestos, consumo y soporte.

### Cuándo NO vender Telemed (aún)

- Clínicas con >20 doctores que necesitan integración profunda con sistemas hospitalarios (HIS/ERP) → falta API pública y FHIR completo
- Clínicas que requieren Axon por exigencia de una aseguradora específica → dependencia contractual
- Médicos individuales que ya pagan Axon con descuento por volumen de grupo → difícil competir en precio puro

---

## 9. PROYECCIÓN DE REVENUE

### Escenario conservador (mes 12)

| Plan | Clínicas | Revenue mensual |
|------|----------|----------------|
| Starter | 20 | 580€ |
| Professional | 15 | 885€ |
| Business | 5 | 595€ |
| Add-ons promedio | 40 clínicas × 2 add-ons | 960€ |
| **Total MRR** | | **3,020€** |

### Escenario optimista (mes 12)

| Plan | Clínicas | Revenue mensual |
|------|----------|----------------|
| Starter | 50 | 1,450€ |
| Professional | 40 | 2,360€ |
| Business | 15 | 1,785€ |
| Servicios custom | — | 1,000€ |
| Add-ons promedio | 107 clínicas × 2.5 add-ons | 3,100€ |
| **Total MRR** | | **9,695€** |
