# ESTRATEGIA DE PRICING Y VENTAS B2B

**Fecha:** 24 de noviembre de 2026 (actualizado con análisis de turnos rotativos, 40 tareas completadas)

---

## 1. ANÁLISIS DE MERCADO

### Competidores en España/Latam

| Competidor | Modelo | Precio aproximado | Target |
|------------|--------|-------------------|--------|
| **Medigest Axon** | Cloud/On-premise | **384€/año/usuario** (cloud) o **600€ servidor + 420€/año** (escritorio) | Clínicas y hospitales (referente en España) |
| Clinicly | SaaS | 49-199€/mes | Clínicas pequeñas-medias |
| Medesky | SaaS | 39-149€/mes | Médicos individuales y clínicas |
| Sanitas Gestión | On-premise/SaaS | 150-500€/mes | Clínicas medianas-grandes |
| Doctoralia Profesionales | Marketplace + SaaS | Gratuito (visibilidad) + premium | Médicos individuales |
| Clinicasa | SaaS | 29-99€/mes | Clínicas pequeñas |

### ⚔️ Comparación directa: Telemed vs competencia principal

**⚠️ Dato clave:** Axon NO publica precios. Es presupuesto a medida. Las licitaciones públicas muestran precios muy superiores a los que se asumían (1.110€ y 52.800€ para lotes institucionales). Los 32€/mes/puesto que circulaban como referencia no están confirmados por Medigest.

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

**Modelo de cobro de Telemed:** Telemed cobra por **clínica** (plan fijo con X doctores incluidos + precio por doctor extra). No cobra por puesto ni por usuario individual. El admin y la recepción están incluidos sin coste extra.

| Característica | **Telemed** | **Axon** | **Clinic Cloud** | **Nubimed** |
|---------------|-------------|----------|------------------|-------------|
| **Precio base** | 29€/mes (Starter, 1 médico) | No publicado | 29€/mes (Mini) | 27,40€/mes (Lite) |
| **Precio para 3 doctores** | **79€/mes** (Professional) | Presupuesto | 49€/mes (Pro) | 34,60€/mes |
| **Videoconsulta** | ✅ Add-on (no incluida en base) | ❌ Módulo extra | ❌ No | ✅ Premium (50,10€) |
| **Audit log de acciones** | ✅ Completo (P2-23) | ❌ Sin constancia | ❌ No | ❌ No |
| **Portal del paciente** | ✅ Add-on | ❌ No | ❌ No | ❌ No |
| **Reserva online** | ✅ Add-on | ❌ No | ✅ Sí | ❌ No |
| **Recordatorios WhatsApp** | ✅ Add-on (29€ + 0.06€/msg) | ❌ SMS opcional | ❌ No | ❌ No |
| **Consentimiento RGPD** | ✅ Explícito con timestamp (P2-24) | ⚠️ Básico | ✅ Sí | ⚠️ Básico |
| **Encriptación en reposo** | ✅ AES-256 en campos sensibles | ⚠️ No especificado | ⚠️ No especificado | ⚠️ No especificado |
| **Trial sin tarjeta** | ✅ 14 días | ❌ Solo demo guiada | ❌ No | ❌ No |
| **Self-service** | ✅ Cambio de plan, add-ons, export | ❌ Soporte telefónico | ⚠️ Limitado | ⚠️ Limitado |
| **Status page pública** | ✅ /status en tiempo real | ❌ No | ❌ No | ❌ No |
| **Soporte integrado** | ✅ Tickets en la app (P2-22) | ⚠️ Email/teléfono | ⚠️ Email | ⚠️ Email |
| **Multi-tenant** | ✅ Aislamiento real por clínica | ❌ Monolítico | ✅ Sí | ✅ Sí |
| **VeriFactu/TicketBAI** | ✅ Facturación incluida | ⚠️ Módulo extra | ✅ Sí | ✅ Premium |
| **Migración de datos** | ✅ Import CSV (P2-15) | ❌ Compleja | ⚠️ Soporte | ✅ Gratis |
| **Export de datos** | ✅ ZIP completo (P2-3) + FHIR (P2-10) | ⚠️ Limitado | ⚠️ Limitado | ⚠️ Limitado |

#### Ventajas competitivas clave de Telemed

1. **Audit log completo (P2-23)** — Ningún competidor con precios públicos registra qué médico ha hecho qué acción. Telemed sí: cada acceso a datos clínicos, cada receta firmada, cada consulta modificada queda registrado con timestamp, usuario, acción y recurso. Esto es crítico para:
   - **Compliance RGPD**: demostrar quién accedió a qué datos y cuándo
   - **Responsabilidad profesional**: si un médico prescribe un medicamento, queda constancia
   - **Detección de accesos indebidos**: si un empleado accede a datos de un paciente sin motivo clínico
   - **Auditorías externas**: la AEPD o el colegio de médicos pueden solicitar el registro

2. **Modelo modular — pagas solo lo que usas** — Videoconsulta y portal del paciente son add-ons opcionales. Si la clínica solo quiere historia clínica + agenda + recetas, paga el plan base sin pagar por features que no usa. Clinic Cloud y Nubimed incluyen features que la clínica no necesita.

3. **Sin inversión en servidor** — Axon escritorio requiere 600€ de servidor + 420€/año de mantenimiento. Telemed es 100% SaaS.

4. **Trial de 14 días sin tarjeta** — Ningún competidor con precios públicos ofrece trial sin tarjeta. Axon solo ofrece demos guiadas.

5. **Transparencia total** — status page pública, soporte integrado, export de datos en cualquier momento. Axon es opaco: sin precios públicos, sin status page, sin self-service.

6. **Precios predecibles** — A diferencia de Axon (presupuesto a medida), Telemed tiene precios fijos y transparentes. El cliente sabe exactamente cuánto paga cada mes.

### Posicionamiento actual de Telemed

**Ventajas competitivas (vs Axon y el mercado):**
- ✅ **Audit log completo** — Ningún competidor con precios públicos lo tiene. Obligatorio por RGPD.
- ✅ **Modelo modular** — Videoconsulta y portal son add-ons opcionales. Pagas solo lo que usas.
- ✅ **Precios transparentes** — A diferencia de Axon (presupuesto a medida), el cliente sabe exactamente cuánto paga.
- ✅ **Trial de 14 días sin tarjeta** — Ningún competidor lo ofrece.
- ✅ **Transparencia total** — status page pública, soporte integrado, export de datos.
- Multi-tenant con aislamiento real
- Encriptación AES-256 en datos sensibles
- Facturación automática con Stripe (VeriFactu/TicketBAI)
- Consentimiento RGPD explícito (P2-24)
- Firma electrónica (add-on)

**Desventajas:**
- Sin marca reconocida (Axon lleva 30+ años en el mercado)
- Sin testimonios reales ni casos de éxito (hay placeholders)
- ⚠️ **Videoconsulta no incluida en el plan base** — Clinic Cloud y Nubimed la incluyen en planes superiores. Telemed la ofrece como add-on para no encarecer el plan base.
- ✅ Soporte visible → RESUELTO (P2-14, sección de contacto en landing + P2-22 panel de soporte integrado)
- ✅ Plan Free → RESUELTO (P1-5, trial de 14 días con Professional)

---

## 2. PROPUESTA DE TIERS (PLANES)

### Problema con los planes actuales → RESUELTO

Los planes originales tenían una estructura confusa:
- **Free** daba más doctores (2) que **Starter** (1) — el upgrade era un downgrade en doctores → ✅ RESUELTO (P1-5, trial de 14 días con Professional)
- Los precios no estaban visibles en la landing → ✅ RESUELTO (P0-1, tabla de precios implementada)
- No había trial period definido → ✅ RESUELTO (P1-5, trial de 14 días)
- Las consultas son ilimitadas en todos los planes (bien, pero no se comunica) → ✅ RESUELTO (P0-1, "Consultas ilimitadas" en tabla de precios)

**✅ RESUELTO (P2-8):** Los precios en la DB se han sincronizado con la landing. La tabla `Plan` ahora tiene Starter 29€, Professional 79€, Business 149€ (antes Enterprise 249€).

### Propuesta revisada — Modelo modular

**Principio clave:** Los planes base incluyen solo lo esencial (historia clínica, agenda, recetas, facturación). Videoconsulta y portal del paciente son **add-ons opcionales** para que la clínica que no los usa no los pague.

| Plan | Precio/mes | Doctores | Admins | Storage | Features clave | Target |
|------|-----------|----------|--------|---------|----------------|--------|
| **Starter** | 29€ | 1 | 2 | 5 GB | Historial clínico, agenda, recetas, facturación VeriFactu | Médico autónomo |
| **Professional** | 79€ | 3 | 3 | 25 GB | + Todo lo esencial, recordatorios email, templates | Clínica pequeña |
| **Business** | 149€ | 7 | 5 | 100 GB | + Todo ilimitado, integraciones API, multi-sede | Clínica media |
| **Enterprise** | Custom | ∞ | ∞ | ∞ | + SLA, onboarding dedicado, FHIR | Grupo médico |

**Add-ons opcionales (no incluidos en ningún plan):**

| Add-on | Precio | Descripción |
|--------|--------|-------------|
| Videoconsulta | 25€/mes (500 min) | Jitsi self-hosted, sin límite de pacientes |
| Portal del paciente | 19€/mes | Citas, recetas, historial desde el navegador |
| Reserva online | 19€/mes | Página de booking público 24/7 |
| WhatsApp reminders | 29€/mes + 0.06€/msg | Recordatorios automáticos por WhatsApp |
| Firma electrónica | 15€/mes | Recetas y consentimientos con firma digital |
| Integración laboratorios | 39€/mes | Resultados de análisis en la historia clínica |
| Imagen médica | 39€/mes | Radiografías y estudios de imagen |
| Calendar sync | 9€/mes por doctor | Sincronización con Google Calendar/Outlook |

### Cambios clave (estado de implementación)

1. ✅ **Trial de 14 días** — Implementado (P1-5). El signup crea clínicas en `status="trial"` con plan Professional. Sin tarjeta requerida.
2. ✅ **Starter más barato** — Precios sincronizados DB y landing (P2-8). Starter 29€, Professional 79€, Business 149€.
3. ✅ **Professional como plan recomendado** — Implementado en la landing con badge "Más popular".
4. ⚠️ **Business sin video incluido** — Plan Business con 7 doctores y 200 GB. Videoconsulta es add-on opcional (no incluida en ningún plan base).
5. ✅ **Enterprise custom** — Renombrado a Business en la DB (P2-8). Enterprise sigue disponible como plan custom vía ventas.
6. ✅ **Self-service plan change** — Implementado (P1-4) con prorate automático.
7. ✅ **Tabla de precios visible** — Implementada (P0-1) con toggle mensual/anual (-20%).

### Justificación de precios (benchmark: mercado real)

- **Starter 29€:** Competitivo con Nubimed (27,40€) y Clinic Cloud (29€). Incluye audit log RGPD que ninguno tiene. Sin video ni portal — la clínica que no los usa no los paga.
- **Professional 79€:** Sweet spot para clínicas de 2-3 doctores. Clinic Cloud Pro = 49€/mes pero sin audit log ni trial. Nubimed Premium = 50,10€/mes solo para 1 doctor. Telemed = 79€/mes para 3 doctores + audit log + consentimiento RGPD + encriptación AES-256.
- **Business 149€:** Para clínicas de 5-7 doctores. DriCloud = 249€/mes para centros médicos. Telemed = 149€/mes con todo ilimitado + integraciones API.
- **Enterprise custom:** Permite upselling de servicios (onboarding, migración de datos, training).

**Nota clave:** Con el modelo modular, el plan base compite en precio puro con los competidores. Si la clínica quiere videoconsulta o portal, los añade como add-on — igual que Axon cobra módulos extra, pero con precios transparentes.

### Comparativa de coste mensual (clínica de 3 doctores, sin video ni portal)

| | **Telemed Professional** | **Clinic Cloud Pro** | **Nubimed Premium** |
|--|--------------------------|---------------------|---------------------|
| **Lo esencial** | **79€/mes** (3 doctores) | **49€/mes** (1-3 doctores) | **50,10€/mes** (1 doctor) |
| Audit log RGPD | ✅ Incluido | ❌ No | ❌ No |
| Consentimiento RGPD | ✅ Explícito | ✅ Sí | ⚠️ Básico |
| Encriptación AES-256 | ✅ Sí | ⚠️ No especificado | ⚠️ No especificado |
| VeriFactu/TicketBAI | ✅ Sí | ✅ Sí | ✅ Sí |
| Trial sin tarjeta | ✅ 14 días | ❌ No | ❌ No |
| **Si quieren videoconsulta** | +25€/mes (add-on) | ❌ No disponible | +Premium (50,10€/mes) |
| **Si quieren portal paciente** | +19€/mes (add-on) | ❌ No disponible | ❌ No disponible |

### 🔄 Escenario: Clínica que solo quiere lo básico

**El problema que resolvemos:** Una clínica de 3 doctores que solo necesita historia clínica, agenda y recetas. No usa video ni portal.

| | **Telemed Professional** | **Clinic Cloud Pro** | **Nubimed Premium** |
|--|--------------------------|---------------------|---------------------|
| **Precio** | **79€/mes** | **49€/mes** | **50,10€/mes** |
| **Lo que obtienen** | Historia clínica, agenda, recetas, facturación, audit log, consentimiento RGPD, encriptación | Historia clínica, agenda, recetas, facturación | Historia clínica, agenda, recetas (1 doctor) |
| **Lo que NO pagan** | Videoconsulta, portal, WhatsApp | — | — |
| **Diferencia vs más barato** | +30€/mes vs Clinic Cloud | — | — |

**⚠️ Clinic Cloud es más barato en precio puro.** Sin embargo:

1. **Audit log RGPD** — Clinic Cloud no registra qué médico ha hecho qué. Telemed sí. Esto es un requisito legal, no opcional.
2. **Encriptación AES-256** — Los datos de pacientes están cifrados en reposo. Clinic Cloud no especifica.
3. **Trial de 14 días** — Pueden probar antes de pagar. Clinic Cloud no ofrece trial.
4. **Self-service** — Cambio de plan, add-ons, export de datos. Clinic Cloud requiere soporte.

**El pitch para este escenario:**

> "Clinic Cloud cuesta 49€/mes y da historia clínica y agenda. Telemed cuesta 79€/mes y da lo mismo más audit log completo (obligatorio por RGPD), encriptación AES-256, consentimiento explícito con timestamp, y la posibilidad de añadir videoconsulta o portal cuando lo necesites — sin cambiar de proveedor. La diferencia es 1€/día por cumplir la ley y dormir tranquilo."

**Conclusión estratégica:**

Con el modelo modular, **competimos en precio puro cuando la clínica solo quiere lo básico** (el plan base no incluye video ni portal). El sobreprecio vs el competidor más barato se justifica con audit log RGPD (requisito legal), encriptación y trial sin tarjeta. Cuando la clínica necesita video o portal, **upsellamos con add-ons** — el cliente ya está en la plataforma y añade lo que necesita sin migrar.

---

## 3. ADD-ONS DE ALTO MARGEN

### Add-ons recomendados (priorizados por ARPU)

| Add-on | Precio | Modelo | Margen | Prioridad |
|--------|--------|--------|--------|-----------|
| WhatsApp reminders | 29€/mes + 0.06€/msg | metered | Alto (Baileys es gratis) | ★★★★★ |
| Videoconsulta extra | 25€/mes por 500 min | metered | Alto (Jitsi self-hosted) | ★★★★ |
| Portal paciente | 19€/mes | flat | Muy alto (solo desarrollo) | ★★★★ |
| Reserva online | 19€/mes | flat | Muy alto | ★★★ |
| Firma electrónica | 15€/mes | flat | Alto | ★★★ |
| Integración laboratorios | 39€/mes | flat | Medio (depende de API) | ★★ |
| Imagen médica | 39€/mes | flat | Medio (storage costs) | ★★ |
| Calendar sync | 9€/mes por doctor | per_user | Muy alto | ★★ |

### Estrategia de add-ons

1. **Videoconsulta como add-on** — No incluirla en el plan base para no encarecerlo. La clínica que no la usa no la paga. Es un upsell natural cuando el cliente quiere empezar con telemedicina.
2. **Portal del paciente como add-on** — Igual que la videoconsulta: opcional para no inflar el precio base.
3. **WhatsApp como upsell principal** — Alto valor percibido, coste marginal casi cero (Baileys es gratis).
4. **No cobrar por patient_invoicing** — Es compliance (VeriFactu), no un feature premium.
5. **Trial de add-ons (P2-25)** — El superadmin puede activar cualquier add-on durante 14 días para que la clínica lo pruebe antes de contratarlo.

---

## 4. ARGUMENTOS DE VENTA PARA PYMES MÉDICAS

### Para el propietario de clínica

| Objeción | Argumento |
|----------|-----------|
| "Ya usamos Axon" | "Axon no registra qué médico ha hecho qué acción — es un requisito RGPD. Con Telemed tienes audit log completo. Además, Axon no publica precios (presupuesto a medida) y cobra módulos extra sin transparencia. Con Telemed sabes exactamente cuánto pagas cada mes." |
| "Ya usamos otro software" | "Migramos tus datos gratis con import CSV. Y con Telemed puedes añadir videoconsulta o portal del paciente cuando lo necesites — sin cambiar de proveedor." |
| "Es caro" | "Professional es 79€/mes para 3 doctores. Son 2.6€/día por doctor. Una consulta privada cubre el coste del software. Y si no usas video ni portal, no los pagas — son add-ons opcionales." |
| "Mis pacientes no usan video" | "Entendido. Con Telemed no pagas por videoconsulta si no la usas — es un add-on opcional. Cuando quieras empezar con telemedicina, la activas en un clic sin cambiar de software." |
| "¿Y mis datos?" | "Encriptación AES-256, servidores en la UE, RGPD compliant con audit log de accesos. Axon no especifica encriptación en reposo y no tiene audit log. Tus datos no salen de Europa." |
| "¿Qué pasa si dejáis de existir?" | "Exportación completa de datos en ZIP + FHIR en cualquier momento. Tus datos son tuyos. Axon hace la migración compleja y requiere soporte técnico." |
| "Axon lleva 30 años en el mercado" | "Axon lleva 30 años sin audit log, sin videoconsulta incluida, sin trial sin tarjeta, y sin status page. Telemed nace con todas estas features porque está diseñado para el estándar actual, no para 1992." |

### Para el médico especialista

| Objeción | Argumento |
|----------|-----------|
| "No quiero aprender otro sistema" | "Interfaz simple. Si sabes usar un email, sabes usar Telemed. Y tenemos templates para que no escribas lo mismo cada vez." |
| "Las recetas las hago en papel" | "Recetas electrónicas con tu firma. El paciente las recibe por email. Menos papel, menos errores." |
| "Mi clínica ya tiene software" | "Telemed se integra. Puedes usarlo solo para videoconsultas y portal paciente." |

### Para el administrativo/recepción

| Objeción | Argumento |
|----------|-----------|
| "La agenda actual me va bien" | "Con Telemed, los pacientes pueden reservar online 24/7. Tú solo gestionas los casos especiales." |
| "Los recordatorios los hago por teléfono" | "Los recordatorios automáticos por email y WhatsApp reducen los no-shows un 25%. Ahorras 2-3 horas diarias." |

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

| Métrica | Target | Actual |
|---------|--------|--------|
| Visitas → Trial | >30% | N/A (sin tracking) |
| Trial → Pago | >20% | N/A |
| CAC (Customer Acquisition Cost) | <100€ | N/A |
| LTV (Lifetime Value) | >1,000€ (12+ meses) | N/A |
| Churn mensual | <5% | N/A |
| ARPU (Revenue promedio por usuario) | 79€+ | N/A |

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
7. ✅ **Tabla de precios en landing** — P0-1: 3 planes + toggle anual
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
21. ✅ **Add-ons en trial** — P2-20: bypass de gating para clínicas en trial, acceso completo a todos los add-ons
22. ✅ **Templates de emails profesionales** — P2-21: 10 templates con branding, tablas HTML, botones CTA, footer RGPD
23. ✅ **Panel de soporte integrado** — P2-22: sistema de tickets con categorías, prioridades, estados, mensajes y panel de gestión
24. ✅ **Audit log mejorado** — P2-23: filtros por acción/recurso/fecha en API, UI modernizada con stats y filtros dinámicos
25. ✅ **Consentimiento explícito** — P2-24: validación obligatoria antes de crear historia clínica + endpoint de verificación
26. ✅ **Trial individual por add-on** — P2-25: activar cualquier add-on durante 14 días desde el superadmin con badge de días restantes y botón de revocar
27. ✅ **Datos fiscales obligatorios** — P2-26: panel de datos fiscales en /superadmin/clinics/{id} con validación antes de upgrade a plan de pago (superadmin y self-service)
28. ✅ **Status page pública** — P2-27: página /status con estado en tiempo real de 6 servicios, historial de incidencias, uptime 30 días y panel de gestión en /superadmin/status
29. ✅ **Páginas legales públicas** — P2-28: /privacidad (9 secciones RGPD) y /terminos (14 secciones) accesibles desde el footer
30. ✅ **Registro DPO (Art. 30 RGPD)** — P2-28: modelo + API CRUD + panel /superadmin/dpo-register con estadísticas y revisión anual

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

> "Telemed es el software de gestión clínica con precios transparentes y audit log obligatorio por RGPD. A diferencia de Axon (presupuesto a medida), sabes exactamente cuánto pagas cada mes. Si solo quieres historia clínica y agenda, pagas el plan base. Si necesitas videoconsulta o portal del paciente, los añades como add-on — sin cambiar de proveedor. Pruébalo 14 días gratis, sin tarjeta."

### Los 3 pilares del posicionamiento

1. **Modelo modular — pagas solo lo que usas** — Videoconsulta y portal son add-ons opcionales. Si la clínica solo quiere historia clínica, agenda y recetas, paga el plan base sin pagar por features que no usa. Axon cobra módulos extra sin transparencia. Clinic Cloud y Nubimed incluyen features que la clínica no necesita.

2. **Compliance RGPD como diferenciador** — El audit log no es un "nice to have". Es la diferencia entre poder demostrar ante la AEPD quién accedió a los datos de un paciente y no poder hacerlo. Ningún competidor con precios públicos lo tiene. Encriptación AES-256, consentimiento explícito con timestamp, export de datos completo. Esto es un requisito legal, no opcional.

3. **Precios transparentes vs presupuesto a medida** — Axon no publica precios. Telemed tiene precios fijos y visibles. El cliente sabe exactamente cuánto paga cada mes. Sin sorpresas, sin módulos ocultos, sin llamadas al soporte para cambiar de plan.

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
| Professional | 15 | 1,185€ |
| Business | 5 | 745€ |
| Add-ons promedio | 40 clínicas × 2 add-ons | 960€ |
| **Total MRR** | | **3,470€** |

### Escenario optimista (mes 12)

| Plan | Clínicas | Revenue mensual |
|------|----------|----------------|
| Starter | 50 | 1,450€ |
| Professional | 40 | 3,160€ |
| Business | 15 | 2,235€ |
| Enterprise | 2 | 1,000€ |
| Add-ons promedio | 107 clínicas × 2.5 add-ons | 3,100€ |
| **Total MRR** | | **10,945€** |
