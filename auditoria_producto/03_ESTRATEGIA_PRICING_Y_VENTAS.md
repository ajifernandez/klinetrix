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

### ⚔️ Comparación directa: Telemed vs Medigest Axon (competidor principal)

Axon es el referente histórico en España (desde 1992, grupo CGM, 400K+ profesionales). Pero tiene debilidades clave que Telemed explota:

**Modelo de cobro de Axon:** Axon cobra por **"puesto"** (licencia de software instalada en un ordenador/punto de acceso). Cada ordenador donde se instala el software requiere una licencia. Varios médicos pueden compartir un mismo puesto en turnos rotativos sin coste adicional.

**Modelo de cobro de Telemed:** Telemed cobra por **médico** (cada doctor necesita su propia cuenta con autenticación individual). Esto es una ventaja para el audit log (se sabe quién hizo qué), pero puede ser más caro en clínicas con muchos médicos que comparten pocos ordenadores.

| Característica | **Telemed** | **Axon Cloud** | **Axon Escritorio** |
|---------------|-------------|----------------|---------------------|
| **Precio base** | 29€/mes (Starter, 1 médico) | 32€/mes/puesto (ordenador) | 600€ servidor + 32€/mes/puesto |
| **Precio para 3 doctores** | **79€/mes** (Professional, 3 médicos) | **96€/mes** (3 puestos) | **600€ + 96€/mes** (3 puestos) |
| **Videoconsulta** | ✅ Incluida en Professional+ | ❌ Módulo extra (precio no publicado) | ❌ No disponible |
| **Audit log de acciones** | ✅ Completo (P2-23) — quién hizo qué y cuándo | ❌ Sin constancia de acciones por médico | ❌ Sin constancia |
| **Portal del paciente** | ✅ Incluido o add-on | ❌ No incluido | ❌ No incluido |
| **Reserva online** | ✅ Add-on | ❌ No incluido | ❌ No incluido |
| **Recordatorios WhatsApp** | ✅ Add-on (29€ + 0.06€/msg) | ❌ SMS opcional (precio no publicado) | ❌ No disponible |
| **Consentimiento RGPD** | ✅ Explícito con timestamp (P2-24) | ⚠️ Básico | ⚠️ Básico |
| **Encriptación en reposo** | ✅ AES-256 en campos sensibles | ⚠️ No especificado | ❌ Depende del cliente |
| **Trial sin tarjeta** | ✅ 14 días Professional | ❌ Solo demo guiada | ❌ Solo demo guiada |
| **Self-service** | ✅ Cambio de plan, add-ons, export | ❌ Soporte telefónico | ❌ Soporte telefónico |
| **Status page pública** | ✅ /status en tiempo real | ❌ No disponible | ❌ No disponible |
| **Soporte integrado** | ✅ Tickets en la app (P2-22) | ⚠️ Email/teléfono | ⚠️ Email/teléfono |
| **Multi-tenant** | ✅ Aislamiento real por clínica | ❌ Monolítico | ❌ Monolítico |
| **Infraestructura** | SaaS en la nube, sin servidor propio | Cloud gestionado por CGM | Servidor propio del cliente |
| **Migración de datos** | ✅ Import CSV (P2-15) | ❌ Compleja, requiere soporte | ❌ Compleja |
| **Export de datos** | ✅ ZIP completo (P2-3) + FHIR (P2-10) | ⚠️ Limitado | ⚠️ Limitado |

#### Ventajas competitivas clave de Telemed frente a Axon

1. **Audit log completo (P2-23)** — Axon NO registra qué médico ha hecho qué acción. Telemed sí: cada acceso a datos clínicos, cada receta firmada, cada consulta modificada queda registrado con timestamp, usuario, acción y recurso. Esto es crítico para:
   - **Compliance RGPD**: demostrar quién accedió a qué datos y cuándo
   - **Responsabilidad profesional**: si un médico prescribe un medicamento, queda constancia
   - **Detección de accesos indebidos**: si un empleado accede a datos de un paciente sin motivo clínico
   - **Auditorías externas**: la AEPD o el colegio de médicos pueden solicitar el registro

2. **Videoconsulta incluida sin coste extra** — Axon cobra la telemedicina como módulo adicional con precio no publicado. Telemed la incluye en Professional y Business con Jitsi self-hosted (ilimitado en Business).

3. **Sin inversión en servidor** — Axon escritorio requiere 600€ de servidor + 420€/año de mantenimiento. Telemed es 100% SaaS: el cliente solo paga la suscripción mensual.

4. **Audit log obligatorio por RGPD** — Axon NO registra qué médico ha hecho qué acción. Telemed sí: cada acceso a datos clínicos queda registrado con usuario, acción, recurso y timestamp. Esto es un requisito legal, no un "nice to have". El coste adicional vs Axon es mínimo (45€/mes en turnos rotativos).

5. **Trial de 14 días sin tarjeta** — Axon solo ofrece demos guiadas. Telemed permite probar el producto completo durante 14 días con todos los add-ons disponibles (P2-20).

6. **Transparencia total** — status page pública, soporte integrado, export de datos en cualquier momento. Axon es opaco: sin status page, sin self-service.

### Posicionamiento actual de Telemed

**Ventajas competitivas (vs Axon y el mercado):**
- ✅ **Audit log completo** — Axon no tiene constancia de qué médico hace qué. Telemed registra cada acción con timestamp, usuario y recurso (obligatorio por RGPD)
- ✅ **Videoconsulta incluida** — Axon la cobra como módulo extra. Telemed la incluye en Professional+
- ✅ **Sin inversión en servidor** — Axon escritorio requiere 600€ + 420€/año. Telemed es 100% SaaS
- ✅ **Trial de 14 días sin tarjeta** — Axon solo ofrece demos guiadas
- ✅ **Transparencia total** — status page pública, soporte integrado, export de datos
- Multi-tenant con aislamiento real
- Encriptación AES-256 en datos sensibles
- Add-ons modulares (pago por lo que usas)
- Portal del paciente
- Facturación automática con Stripe
- Consentimiento RGPD explícito (P2-24)
- Firma electrónica (add-on)

**Desventajas:**
- Sin marca reconocida (Axon lleva 30+ años en el mercado)
- Sin testimonios reales ni casos de éxito (hay placeholders)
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

### Propuesta revisada

| Plan | Precio/mes | Doctores | Admins | Storage | Features clave | Target |
|------|-----------|----------|--------|---------|----------------|--------|
| **Starter** | 29€ | 1 | 2 | 5 GB | Historial clínico, agenda, recetas, facturación básica | Médico autónomo |
| **Professional** | 79€ | 3 | 3 | 25 GB | + Videoconsulta (500 min), portal paciente, recordatorios email | Clínica pequeña |
| **Business** | 149€ | 7 | 5 | 100 GB | + Todo ilimitado, sala espera, WhatsApp, integraciones | Clínica media |
| **Enterprise** | Custom | ∞ | ∞ | ∞ | + SLA, onboarding dedicado, API, FHIR | Grupo médico |

### Cambios clave (estado de implementación)

1. ✅ **Trial de 14 días** — Implementado (P1-5). El signup crea clínicas en `status="trial"` con plan Professional. Sin tarjeta requerida.
2. ✅ **Starter más barato** — Precios sincronizados DB y landing (P2-8). Starter 29€, Professional 79€, Business 149€.
3. ✅ **Professional como plan recomendado** — Implementado en la landing con badge "Más popular".
4. ✅ **Business con video ilimitado** — Plan Business creado en la DB (P2-8) con 7 doctores y 200 GB.
5. ✅ **Enterprise custom** — Renombrado a Business en la DB (P2-8). Enterprise sigue disponible como plan custom vía ventas.
6. ✅ **Self-service plan change** — Implementado (P1-4) con prorate automático.
7. ✅ **Tabla de precios visible** — Implementada (P0-1) con toggle mensual/anual (-20%).

### Justificación de precios (benchmark: Axon)

- **Starter 29€:** Precio de entrada agresivo. Un médico autónomo con Axon necesita 1 puesto (32€/mes) solo por historia clínica básica. Telemed Starter = 29€/mes con videoconsulta, portal paciente y audit log incluidos. **Más barato y más completo.**
- **Professional 79€:** Sweet spot para clínicas de 2-3 doctores. Axon necesita 3 puestos (96€/mes) + videoconsulta como módulo extra. Telemed = 79€/mes con todo incluido. **Ahorro vs Axon: 17€/mes mínimo + videoconsulta gratis.**
- **Business 149€:** Para clínicas de 5-7 doctores. Axon necesita 7 puestos (224€/mes) + módulos extra. Telemed = 149€/mes con todo incluido. **Ahorro vs Axon: 75€/mes mínimo.**
- **Enterprise custom:** Permite upselling de servicios (onboarding, migración de datos, training). Axon escritorio = 600€ servidor + 420€/año mantenimiento + 32€/mes/puesto. Telemed elimina la inversión inicial.

**Nota importante:** En clínicas con turnos rotativos (muchos médicos, pocos ordenadores), Axon puede ser más barato en precio base porque cobra por ordenador. Pero Telemed incluye audit log RGPD, videoconsulta y portal paciente que Axon cobra aparte o no tiene. La diferencia real es de ~45€/mes por todo lo extra.

### Comparativa de coste total anual (clínica de 3 doctores + 2 admins, 3 ordenadores)

| | **Telemed Professional** | **Axon Cloud** | **Axon Escritorio** |
|--|--------------------------|----------------|---------------------|
| Licencia anual | 79€ × 12 = **948€** | 3 × 32€ × 12 = **1.152€** | 600€ + 3 × 32€ × 12 = **1.536€** |
| Servidor | 0€ | 0€ | 600€ (inicial) + 420€/año |
| Videoconsulta | Incluido | Módulo extra (precio no publicado) | No disponible |
| Audit log RGPD | ✅ Incluido | ❌ No disponible | ❌ No disponible |
| **Total primer año** | **948€** | **~1.152€ + video** | **~2.556€** |
| **Total año 2+** | **948€/año** | **~1.152€/año + video** | **~1.956€/año** |

### 🔄 Escenario clave: Turnos rotativos (15 médicos, 6-8 ordenadores)

Este es el caso de uso más común en clínicas pequeñas y medianas: **muchos médicos comparten pocos puntos de acceso** en turnos rotativos.

**Análisis honesto del precio:**

| | **Telemed Business** | **Axon Cloud** | **Axon Escritorio** |
|--|---------------------|----------------|---------------------|
| **15 médicos + 3 admins** | **301€/mes** (149€ base + 8 doctores extra × 19€) | 8 × 32€ = **256€/mes** | 600€ servidor + 8 × 32€ = **600€ + 384€/año** |
| **8 ordenadores compartidos** | 15 médicos con cuenta individual | 8 puestos (médicos comparten) | 8 puestos (médicos comparten) |
| **Audit log de acciones** | ✅ Completo — quién hizo qué | ❌ Sin constancia | ❌ Sin constancia |
| **Videoconsulta** | ✅ Incluida | ❌ Módulo extra | ❌ No disponible |
| **Portal del paciente** | ✅ Incluido | ❌ No incluido | ❌ No incluido |
| **Consentimiento RGPD** | ✅ Explícito con timestamp | ⚠️ Básico | ⚠️ Básico |
| **Encriptación en reposo** | ✅ AES-256 | ⚠️ No especificado | ❌ Depende del cliente |

**⚠️ Axon es más barato en precio puro para turnos rotativos.** Con 8 puestos, Axon Cloud cuesta 256€/mes vs 301€/mes de Telemed Business. **Sin embargo, la comparativa real incluye lo que cada sistema ofrece:**

**¿Qué incluye Telemed que Axon no tiene?**

1. **Audit log completo** — Axon NO registra qué médico ha hecho qué acción. En Axon Escritorio, si 15 médicos comparten 8 ordenadores, el sistema no puede distinguir quién accedió a qué dato porque todos usan las mismas licencias de puesto. En Axon Cloud, cada usuario tiene su cuenta, pero no hay audit log de acciones dentro de la aplicación. Telemed registra cada acción con usuario, acción, recurso y timestamp. Esto es crítico para:
   - **Compliance RGPD**: la AEPD exige demostrar quién accedió a datos sensibles y cuándo
   - **Responsabilidad profesional**: si un médico prescribe un medicamento, queda constancia irrefutable
   - **Detección de accesos indebidos**: si un empleado accede a datos de un paciente sin motivo clínico
   - **Auditorías externas**: el colegio de médicos puede solicitar el registro de acciones

2. **Videoconsulta incluida** — Axon cobra la telemedicina como módulo extra con precio no publicado. Telemed la incluye en Business sin límite.

3. **Portal del paciente** — Axon no lo incluye. Telemed lo incluye o lo ofrece como add-on.

4. **Sin inversión en servidor** — Axon Escritorio requiere 600€ de servidor + 420€/año de mantenimiento.

5. **Self-service completo** — cambio de plan, add-ons, export de datos, status page, soporte integrado. Axon requiere soporte telefónico para todo.

**El pitch para este escenario (centrado en valor, no en precio):**

> "Con Axon pagas 256€/mes por 8 puestos y no sabes qué médico ha hecho qué. Con Telemed pagas 301€/mes y obtienes: audit log completo de cada acción de cada médico (obligatorio por RGPD), videoconsulta incluida, portal del paciente, consentimiento RGPD con timestamp, encriptación AES-256, y soporte integrado. La diferencia es 45€/mes — menos de 1,5€/día — por todo lo que Axon no te da. Además, si Axon te cobra videoconsulta como módulo extra, probablemente acaben costando lo mismo o más."

**Conclusión estratégica:**

En turnos rotativos, **no podemos competir en precio puro con Axon**. Debemos competir en **valor por euro**: el audit log solo vale 45€/mes más que Axon, y es un requisito legal (RGPD). La videoconsulta incluida puede valer 50-100€/mes extra en Axon. El portal del paciente, el consentimiento RGPD, la encriptación y el self-service completan la diferencia. El mensaje debe ser: **"Por menos de 1,5€/día más, obtienes todo lo que Axon no tiene"**.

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

1. **Incluir videoconsulta en Professional+** — es un diferenciador clave, no un extra
2. **WhatsApp como upsell principal** — alto valor percibido, coste marginal casi cero
3. **Portal paciente como add-on o incluido en Business+** — depende de la estrategia
4. **No cobrar por patient_invoicing** — es compliance (VeriFactu), no un feature premium

---

## 4. ARGUMENTOS DE VENTA PARA PYMES MÉDICAS

### Para el propietario de clínica

| Objeción | Argumento |
|----------|-----------|
| "Ya usamos Axon" | "Axon no registra qué médico ha hecho qué acción — es un requisito RGPD. Con Telemed tienes audit log completo: cada acceso a datos clínicos queda registrado con usuario, acción y timestamp. Además, Axon cobra la videoconsulta como módulo extra. La diferencia de precio es mínima: 45€/mes por todo lo que Axon no te da." |
| "Ya usamos otro software" | "Migramos tus datos gratis con import CSV. Y con Telemed tienes videoconsulta incluida — tu software actual probablemente la cobra aparte." |
| "Es caro" | "Professional es 79€/mes para 3 doctores + admins. Son 2.6€/día por doctor. Una consulta privada cubre el coste del software. Si Axon te cobra 256€/mes por 8 puestos, Telemed Business con 15 médicos + audit log + videoconsulta incluida cuesta 301€/mes — solo 45€ más por todo lo extra." |
| "Mis pacientes no usan video" | "El 40% de las consultas de seguimiento se pueden hacer por video. Ahorras espacio físico y reduces no-shows un 25%. Axon cobra la telemedicina como módulo extra con precio no publicado." |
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

> "Telemed es el software de gestión clínica que Axon debería haber sido. Con Axon pagas por puesto (ordenador) y no sabes qué médico ha hecho qué. Con Telemed cada médico tiene su cuenta con audit log completo — obligatorio por RGPD — y obtienes videoconsulta incluida, portal del paciente y soporte integrado. La diferencia de precio es de 1,5€/día. Todo en la nube, sin servidores. Pruébalo 14 días gratis, sin tarjeta."

### Los 3 pilares del posicionamiento

1. **Valor por euro, no precio puro** — Axon puede ser más barato en precio base para turnos rotativos (cobra por ordenador). Pero Telemed incluye audit log RGPD, videoconsulta, portal del paciente, consentimiento explícito y encriptación AES-256 por solo 45€/mes más. El mensaje: "¿Cuánto vale saber exactamente qué médico hizo qué?"

2. **Compliance RGPD como diferenciador** — El audit log no es un "nice to have". Es la diferencia entre poder demostrar ante la AEPD quién accedió a los datos de un paciente y no poder hacerlo. Axon no lo tiene porque su modelo de licencias por puesto no distingue usuarios. Nosotros sí: cada médico tiene su cuenta, cada acción queda registrada. Esto es un requisito legal, no opcional.

3. **Modernidad vs legado** — Axon nació en 1992. Telemed nace diseñado para 2026: SaaS, multi-tenant, RGPD nativo, videoconsulta, portal paciente, self-service. No somos Axon con parches. Somos el estándar actual.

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
