# MEJORAS DE LA LANDING PAGE

**Fecha:** 1 de diciembre de 2026 (catálogo dinámico y claims comerciales revisados)
**Estado:** ✅ ACTUALIZADO — La landing carga add-ons/precios desde la API y aclara las funciones no disponibles.

---

## 1. AUDITORÍA DE CONVERSIÓN ANTERIOR → RESUELTA

### Estado anterior (`frontend/app/page.tsx` — antes de P0-1)

| Elemento | Antes | Después (P0-1) |
|----------|-------|----------------|
| Hero section | Genérico | ✅ Orientado al problema de gestión clínica, sin métricas no verificadas |
| Features | 6 cards técnicas | ✅ 6 cards orientadas a beneficio |
| Tabla de precios | ❌ Ausente | ✅ 3 planes híbridos (P2-29); sin opción anual ficticia |
| Testimonios | ❌ Ausente | ✅ Sustituidos por ejemplos de precios; publicar testimonios solo con autorización real |
| CTA principal | "Probar gratis" | ✅ CTA dual: "Probar 14 días gratis" + "Solicitar demo" |
| FAQ | ❌ Ausente | ✅ 7 preguntas con objeciones de compra |
| Seguridad/RGPD | Mencionado | ✅ Información de privacidad y banner de cookies; no equivale a certificación |
| Footer | Básico | ✅ Con enlaces a Privacidad, Términos, badge RGPD |
| Banner cookies | ❌ Ausente | ✅ Con localStorage persistence |
| Schema.org | ❌ Ausente | ✅ JSON-LD SoftwareApplication |

### Puntuación de conversión: 3/10 → 8/10

La landing ahora responde a las 4 preguntas clave:
1. ✅ **Qué problema resuelve** — sección de pain points antes de features
2. ✅ **Por qué elegir Telemed** — diferenciación en hero y features
3. ✅ **Cuánto cuesta** — tabla de precios con puestos y profesionales nominativos separados
4. ✅ **Si es confiable** — FAQ, datos de contacto y páginas legales; sustituir placeholders antes de publicar claims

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

Organiza agenda, historias clínicas y cobros con cuentas individuales
para cada profesional y módulos opcionales cuando los necesites.

[Probar 14 días gratis]  [Solicitar demo]
Sin tarjeta de crédito · Setup en 5 minutos · Soporte incluido
```

### Sección de Dolor (antes de Features)

**Nueva sección — agregar después del hero:**

```markdown
## ¿Te suena familiar?

❌ Tus pacientes olvidan las citas y pierdes ingresos por no-shows
❌ Pasas horas cada semana con facturas, papeleo y seguimiento telefónico
❌ Necesitas ajustar el coste a los puestos compartidos y a la identidad de cada profesional
❌ Tus médicos pierden tiempo reescribiendo lo mismo en cada historia clínica
❌ No tienes visibilidad real de cómo va la clínica: ingresos, gastos, rendimiento

Telemed resuelve todo esto en una sola plataforma.
```

### Features (reemplazar las 6 cards actuales)

**Actual:** Cards genéricas con iconos y descripciones técnicas.

**Propuesto:** Cards orientadas a beneficio, no a feature:

| Card | Título | Descripción |
|------|--------|-------------|
| 1 | **Agenda inteligente** | Gestiona citas y añade reserva online o recordatorios por WhatsApp solo si los necesitas. |
| 2 | **Historia clínica organizada** | Templates reutilizables, documentos de receta disponibles y notas clínicas; no se afirma integración homologada con un servicio oficial. |
| 3 | **Videoconsulta en validación** | No ofrecerla comercialmente en esta beta hasta validar audio, vídeo y reconexión desde redes externas. |
| 4 | **Facturación clínica** | Gestiona facturas de pacientes y copagos; no hay pasarela ni conexión automática con aseguradoras. |
| 5 | **Portal del paciente opcional** | Añádelo para ofrecer acceso a citas, recetas y documentos desde el navegador. |
| 6 | **Controles de acceso y consentimiento** | Cuentas individuales, registro de acciones clínicas y herramientas de consentimiento; no sustituye una auditoría legal. |

### Tabla de Precios (NUEVA — agregar después de Features)

```markdown
## Planes diseñados para tu clínica

┌─────────────────┬──────────┬──────────────┬──────────┐
│                 │ Starter  │ Professional │ Business │
│                 │   29€    │    59€ ★     │   119€   │
│                 │ /mes     │   /mes       │   /mes   │
├─────────────────┼──────────┼──────────────┼──────────┤
│ Puestos         │    1     │      3       │    6     │
│ Profesionales   │    2     │      6       │   12     │
│ Admins          │ 2 + owner│ 2 + owner    │ 2 + owner│
│ Puesto extra    │   15€    │     14€      │   13€    │
│ Profesional extra│   8€    │      6€      │    5€    │
│ Consultaciones  │  ∞       │      ∞       │    ∞     │
│ Storage         │  10 GB   │    50 GB     │  200 GB  │
│ Videoconsulta   │ No disponible │ No disponible │ No disponible │
│ Portal paciente │  Add-on  │   Add-on     │ Add-on   │
│                 │          │              │          │
│ [Probar gratis] │ [Probar] │  [Probar]    │ [Contact]│
└─────────────────┴──────────┴──────────────┴──────────┘

★ Plan más popular — capacidad para hasta 6 profesionales y 3 puestos

¿Necesitas más capacidad o varias sedes? [Contactar ventas para una propuesta personalizada]

Precios mensuales en euros, antes de IVA. Cada profesional usa una cuenta individual; no se comparten credenciales. Los puestos se configuran contractualmente y no se limitan técnicamente todavía.

Todos los planes incluyen:
✓ Historial clínico electrónico con templates
✓ Documentos de receta disponibles (sin afirmar homologación oficial)
✓ Agenda y gestión de citas
✓ Herramientas de privacidad y consentimiento
✓ Actualizaciones incluidas
✓ Sin costes de setup ni permanencia (confirmar condiciones contractuales)
```

### Ejemplos de tarifa (en lugar de testimonios ficticios)

```markdown
## Ejemplos de cuota mensual (antes de IVA)

- 3 profesionales y 2 puestos: 52€/mes en Starter o 59€/mes en Professional.
- 15 profesionales y 8 puestos: 160€/mes en Business.
- Portal y otros add-ons publicados se cobran aparte; la videoconsulta no está disponible en esta beta.

No publicar testimonios ni métricas de resultados hasta contar con clientes reales y autorización expresa.
```

### FAQ (NUEVA — agregar antes del footer)

```markdown
## Preguntas frecuentes

**¿Necesito tarjeta de crédito para probar?**
No. Tienes 14 días para probar Professional y los add-ons publicados, sin tarjeta; los productos en desarrollo o retirados no están disponibles.

**¿Puedo migrar mis datos desde otro software?**
La importación cubre pacientes y consultas CSV. Podemos revisar un archivo de muestra y cotizar una puesta en marcha asistida; no es una migración universal de historias, adjuntos o integraciones.

**¿Mis datos están seguros?**
Telemed dispone de controles de acceso, funciones de consentimiento y exportación. Revisa la política de privacidad y el acuerdo de tratamiento para conocer los servicios y ubicaciones concretas.

**¿Qué pasa con la videoconsulta? ¿Necesito instalar algo?**
La videoconsulta todavía no está habilitada para contratar en esta beta. La ofreceremos cuando validemos audio, vídeo y reconexión desde redes externas.

**¿Puedo cancelar en cualquier momento?**
Sí. Sin permanencia, sin penalizaciones. Tus datos los puedes exportar cuando quieras.

**¿Ofrecéis soporte en español?**
El soporte se ofrece mediante el sistema de tickets; consulta los canales y horarios vigentes antes de contratar.

**¿Cumple con VeriFactu?**
La plataforma incluye funciones de facturación clínica. Confirma con Telemed el alcance de VeriFactu aplicable antes de tomar una decisión basada en ese requisito.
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
