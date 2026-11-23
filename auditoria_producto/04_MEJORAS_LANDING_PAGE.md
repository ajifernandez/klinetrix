# MEJORAS DE LA LANDING PAGE

**Fecha:** 23 de noviembre de 2026 (actualizado post-P2-28, 40 tareas completadas)
**Estado:** ✅ IMPLEMENTADO — La landing page se rediseñó completamente siguiendo este documento. Secciones adicionales añadidas: soporte visible (P2-14), modo oscuro (P2-19), enlace a status page (P2-27).

---

## 1. AUDITORÍA DE CONVERSIÓN ANTERIOR → RESUELTA

### Estado anterior (`frontend/app/page.tsx` — antes de P0-1)

| Elemento | Antes | Después (P0-1) |
|----------|-------|----------------|
| Hero section | Genérico | ✅ Orientado a dolor con métricas (no-shows -25%) |
| Features | 6 cards técnicas | ✅ 6 cards orientadas a beneficio |
| Tabla de precios | ❌ Ausente | ✅ 3 planes + toggle mensual/anual |
| Testimonios | ❌ Ausente | ✅ 3 testimonios con métricas |
| CTA principal | "Probar gratis" | ✅ CTA dual: "Probar 14 días gratis" + "Solicitar demo" |
| FAQ | ❌ Ausente | ✅ 7 preguntas con objeciones de compra |
| Seguridad/RGPD | Mencionado | ✅ Badge "Datos cifrados · RGPD" + banner cookies |
| Footer | Básico | ✅ Con enlaces a Privacidad, Términos, badge RGPD |
| Banner cookies | ❌ Ausente | ✅ Con localStorage persistence |
| Schema.org | ❌ Ausente | ✅ JSON-LD SoftwareApplication |

### Puntuación de conversión: 3/10 → 8/10

La landing ahora responde a las 4 preguntas clave:
1. ✅ **Qué problema resuelve** — sección de pain points antes de features
2. ✅ **Por qué elegir Telemed** — diferenciación en hero y features
3. ✅ **Cuánto cuesta** — tabla de precios con 3 planes visibles
4. ✅ **Si es confiable** — testimonios, FAQ, Schema.org, banner RGPD

---

## 2. COPYWRITING IMPLEMENTADO (P0-1)

El siguiente copywriting se implementó en `frontend/app/page.tsx` (543 líneas). Se mantiene aquí como referencia para futuras iteraciones.

### Hero Section

**Actual:**
```
Telemedicina profesional
segura y eficiente

Plataforma integral para clínicas y profesionales de la salud.
Historial clínico electrónico, gestión de citas y facturación — todo en un solo lugar
cumpliendo con RGPD.
```

**Propuesto:**
```
Tu clínica, gestionada en la nube.
Tus pacientes, más cerca que nunca.

El software de gestión clínica que reduce los no-shows un 25%,
elimina el papeleo y te permite atender pacientes por video —
todo cumpliendo RGPD y sin costes ocultos.

[Probar 14 días gratis]  [Solicitar demo]
Sin tarjeta de crédito · Setup en 5 minutos · Soporte incluido
```

### Sección de Dolor (antes de Features)

**Nueva sección — agregar después del hero:**

```markdown
## ¿Te suena familiar?

❌ Tus pacientes olvidan las citas y pierdes ingresos por no-shows
❌ Pasas horas cada semana con facturas, papeleo y seguimiento telefónico
❌ Tu software actual no tiene videoconsulta — o la cobra como extra caro
❌ Tus médicos pierden tiempo reescribiendo lo mismo en cada historia clínica
❌ No tienes visibilidad real de cómo va la clínica: ingresos, gastos, rendimiento

Telemed resuelve todo esto en una sola plataforma.
```

### Features (reemplazar las 6 cards actuales)

**Actual:** Cards genéricas con iconos y descripciones técnicas.

**Propuesto:** Cards orientadas a beneficio, no a feature:

| Card | Título | Descripción |
|------|--------|-------------|
| 1 | **Agenda inteligente** | Reserva online 24/7, recordatorios automáticos por email y WhatsApp. Reduce los no-shows un 25% sin esfuerzo. |
| 2 | **Historia clínica en segundos** | Templates reutilizables, recetas electrónicas y notas clínicas encriptadas. Tus médicos atienden un 30% más de pacientes. |
| 3 | **Videoconsulta integrada** | Salas seguras con un clic. Sin software adicional para el paciente. Incluida en tu plan — sin coste por consulta. |
| 4 | **Facturación automática** | Cobra con tarjeta, genera facturas con VeriFactu, gestiona seguros y copagos. Todo sin salir de la plataforma. |
| 5 | **Portal del paciente** | Tus pacientes acceden a sus citas, recetas y documentos desde cualquier dispositivo. Menos llamadas, más satisfacción. |
| 6 | **RGPD desde el día 1** | Datos encriptados AES-256, servidores en la UE, registro de auditoría y consentimiento explícito. Sin sorpresas legales. |

### Tabla de Precios (NUEVA — agregar después de Features)

```markdown
## Planes diseñados para tu clínica

[Botón toggle: Mensual / Anual (ahorra 20%)]

┌─────────────────┬──────────┬──────────────┬──────────┐
│                 │ Starter  │ Professional │ Business │
│                 │   29€    │    79€ ★     │   149€   │
│                 │ /mes     │   /mes       │   /mes   │
├─────────────────┼──────────┼──────────────┼──────────┤
│ Doctores        │    1     │      3       │    7     │
│ Admins          │    2     │      3       │    5     │
│ Consultaciones  │  ∞       │      ∞       │    ∞     │
│ Storage         │   5 GB   │    25 GB     │  100 GB  │
│ Videoconsulta   │   —      │   500 min    │    ∞     │
│ Portal paciente │   —      │      ✓       │    ✓     │
│ Recordatorios   │  Email   │  Email+WA    │  Email+WA│
│ Facturación     │  Básica  │   Completa   │ Completa │
│ Soporte         │  Email   │  Prioritario  │ Dedicado │
│                 │          │              │          │
│ [Probar gratis] │ [Probar] │  [Probar]    │ [Contact]│
└─────────────────┴──────────┴──────────────┴──────────┘

★ Plan más popular — recomendado para clínicas de 2-3 doctores

¿Necesitas más? Plan Enterprise custom para grupos médicos. [Contactar ventas]

Todos los planes incluyen:
✓ Historial clínico electrónico con templates
✓ Recetas electrónicas
✓ Agenda y gestión de citas
✓ Cumplimiento RGPD completo
✓ Actualizaciones incluidas
✓ Sin costes de setup ni permanencia
```

### Social Proof (NUEVA — agregar después de Precios)

```markdown
## Lo que dicen nuestros clientes

[Testimonio 1 — placeholder]
"Desde que usamos Telemed, los no-shows bajaron un 30% y mis médicos
están más contentos. La videoconsulta es un game-changer."
— Dra. María García, Clínica Salud Integral (3 doctores)

[Testimonio 2 — placeholder]
"Migramos desde un software antiguo en un día. El equipo de Telemed
nos ayudó con todo. Ahora facturo un 15% más con el mismo tiempo."
— Dr. Carlos López, Medicina Familiar

[Testimonio 3 — placeholder]
"El portal del paciente redujo las llamadas a recepción un 40%.
Mis administrativas pueden centrarse en lo importante."
— Ana Martínez, Gerente Clínica Dental Sonríe

[Nota: Reemplazar con testimonios reales cuando existan]
```

### FAQ (NUEVA — agregar antes del footer)

```markdown
## Preguntas frecuentes

**¿Necesito tarjeta de crédito para probar?**
No. Tienes 14 días gratis con todas las funciones de Professional. Sin tarjeta, sin compromiso.

**¿Puedo migrar mis datos desde otro software?**
Sí. Importamos desde Excel, CSV y los principales software de gestión clínica. Te ayudamos gratis en la migración.

**¿Mis datos están seguros?**
Sí. Encriptación AES-256 en datos sensibles, servidores en la UE, cumplimiento RGPD total. Tus datos nunca salen de Europa.

**¿Qué pasa con la videoconsulta? ¿Necesito instalar algo?**
No. Las salas de video se generan automáticamente con un clic. Tus pacientes entran con un enlace — sin instalar nada.

**¿Puedo cancelar en cualquier momento?**
Sí. Sin permanencia, sin penalizaciones. Tus datos los puedes exportar cuando quieras.

**¿Ofrecéis soporte en español?**
Sí. Soporte por email en todos los planes, por teléfono en Business y dedicado en Enterprise.

**¿Cumple con VeriFactu?**
Sí. Las facturas generadas incluyen la cadena hash VeriFactu requerida por la AEAT.
```

### CTA Final (NUEVA — antes del footer)

```markdown
## Empieza hoy. Sin riesgo.

Únete a las clínicas que ya gestionan sus consultas de forma más inteligente.

[Probar 14 días gratis]  [Hablar con ventas]
Setup en 5 minutos · Sin tarjeta · Soporte incluido
```

---

## 3. ELEMENTOS TÉCNICOS A AGREGAR

### Banner de cookies

```tsx
// Componente simple con accept/decline
// Guardar preferencia en localStorage
// Mostrar en primera visita
```

### Schema.org markup

Añadir JSON-LD para SEO:
```json
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "name": "Telemed",
  "applicationCategory": "HealthApplication",
  "operatingSystem": "Web",
  "offers": {
    "@type": "Offer",
    "price": "29",
    "priceCurrency": "EUR"
  }
}
```

### Analytics

- Google Analytics 4 o Plausible (RGPD-friendly)
- Tracking de eventos: CTA clicks, scroll depth, time on page
- A/B testing de hero copy

### Open Graph / Twitter Cards

```html
<meta property="og:title" content="Telemed — Software de gestión clínica" />
<meta property="og:description" content="Reduce no-shows, elimina papeleo y atiende por video. Desde 29€/mes." />
<meta property="og:image" content="/og-image.png" />
```

---

## 4. CHECKLIST DE IMPLEMENTACIÓN

### Contenido
- [x] Reemplazar hero con copy propuesto — ✅ P0-1
- [x] Agregar sección de dolor — ✅ P0-1
- [x] Reemplazar 6 feature cards con versión orientada a beneficio — ✅ P0-1
- [x] Agregar tabla de precios con 3-4 planes — ✅ P0-1
- [x] Agregar sección de testimonios (placeholder inicialmente) — ✅ P0-1
- [x] Agregar FAQ con 7+ preguntas — ✅ P0-1
- [x] Agregar CTA final — ✅ P0-1
- [x] Agregar banner de cookies — ✅ P0-1
- [x] Agregar sección de soporte visible (email, teléfono, chat) — ✅ P2-14

### Técnico
- [x] Añadir Schema.org JSON-LD — ✅ P0-1
- [ ] Configurar analytics (Plausible recomendado por RGPD)
- [ ] Añadir Open Graph meta tags
- [ ] Optimizar imágenes (WebP, lazy loading)
- [ ] Verificar mobile responsiveness
- [ ] Añadir favicon y manifest
- [ ] Configurar sitemap.xml y robots.txt
- [x] Modo oscuro en toda la app — ✅ P2-19 (toggle en header, persistencia en localStorage, detección de preferencia del sistema)

### Legal
- [x] Política de privacidad pública (`/privacidad`) — ✅ P2-28 (9 secciones RGPD completas)
- [x] Términos y condiciones públicos (`/terminos`) — ✅ P2-28 (14 secciones completas)
- [ ] Añadir aviso legal si falta
- [x] Configurar banner de cookies con consentimiento explícito — ✅ P0-1 (localStorage persistence)

---

## 5. METAS DE CONVERSIÓN

| Métrica | Actual | Target mes 1 | Target mes 3 |
|---------|--------|--------------|--------------|
| Visitas → Trial | N/A | >25% | >30% |
| CTA click rate | N/A | >5% | >8% |
| Time on page | N/A | >2 min | >3 min |
| Bounce rate | N/A | <60% | <45% |
| Trial → Pago | N/A | >15% | >20% |
