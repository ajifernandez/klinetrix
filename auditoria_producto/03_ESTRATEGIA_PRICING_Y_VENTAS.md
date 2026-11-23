# ESTRATEGIA DE PRICING Y VENTAS B2B

**Fecha:** 23 de noviembre de 2026 (actualizado post-P2-28, 40 tareas completadas)

---

## 1. ANÁLISIS DE MERCADO

### Competidores en España/Latam

| Competidor | Modelo | Precio aproximado | Target |
|------------|--------|-------------------|--------|
| Clinicly | SaaS | 49-199€/mes | Clínicas pequeñas-medias |
| Medesky | SaaS | 39-149€/mes | Médicos individuales y clínicas |
| Sanitas Gestión | On-premise/SaaS | 150-500€/mes | Clínicas medianas-grandes |
| Doctoralia Profesionales | Marketplace + SaaS | Gratuito (visibilidad) + premium | Médicos individuales |
| Clinicasa | SaaS | 29-99€/mes | Clínicas pequeñas |

### Posicionamiento actual de Telemed

**Ventajas:**
- Videoconsulta incluida (Jitsi self-hosted, sin coste por paciente)
- Multi-tenant con aislamiento real
- Encriptación AES-256 en datos sensibles
- Add-ons modulares (pago por lo que usas)
- Portal del paciente
- Facturación automática con Stripe

**Desventajas:**
- Sin marca reconocida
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

### Justificación de precios

- **Starter 29€:** Precio de entrada agresivo. Un médico autónomo gasta ~50-100€ en software actual. 29€ es "no pensar".
- **Professional 79€:** Sweet spot para clínicas de 2-3 doctores. El valor percibido (videoconsulta + portal + recordatorios) justifica el precio.
- **Business 149€:** Para clínicas que ya facturan >10K€/mes en consultas. El software es <2% del revenue.
- **Enterprise custom:** Permite upselling de servicios (onboarding, migración de datos, training).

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
| "Ya usamos otro software" | "Migramos tus datos gratis. Y con Telemed tienes videoconsulta incluida — tu software actual probablemente la cobra aparte." |
| "Es caro" | "Professional es 79€/mes para 3 doctores. Son 2.6€/día por doctor. Una consulta privada cubre el coste del software." |
| "Mis pacientes no usan video" | "El 40% de las consultas de seguimiento se pueden hacer por video. Ahorras espacio físico y reduces no-shows un 25%." |
| "¿Y mis datos?" | "Encriptación AES-256, servidores en la UE, RGPD compliant. Tus datos no salen de Europa." |
| "¿Qué pasa si dejáis de existir?" | "Exportación completa de datos en cualquier momento. Tus datos son tuyos." |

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

## 7. PROYECCIÓN DE REVENUE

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
