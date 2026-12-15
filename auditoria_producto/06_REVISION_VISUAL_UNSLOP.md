# Revisión visual y de UX — referencia Unslop

**Fecha:** 15 de diciembre de 2026

**Alcance:** auditoría estática de pantallas representativas públicas, clínicas, profesionales, pacientes y superadmin. No se modificaron estilos ni flujos.

## Método y dirección de producto

Tomé como referencia el proceso de [Unslop](https://github.com/heydamir/unslop): identificar patrones genéricos, definir una dirección desde el producto y proponer mejoras antes de aplicarlas. La referencia tiene licencia CC BY 4.0; este documento toma su metodología, no copia componentes ni estilos.

La identidad que conviene conservar es la de una herramienta sanitaria de trabajo: azul corporativo y superficies slate, acciones reconocibles, datos legibles y poca decoración. No encontré degradados púrpura, animaciones invasivas ni un lenguaje visual de IA dominante; los problemas principales son semántica/accesibilidad, estados de error y algunas convenciones visuales demasiado genéricas o inconsistentes.

El inventario se basó en `DESIGN.md`, `frontend/tailwind.config.js`, `frontend/app/globals.css`, `frontend/components/ui/components.tsx` y `frontend/components/ui/layout.tsx`, además de estas áreas:

- **Públicas:** `frontend/app/page.tsx`, `frontend/app/contact/page.tsx`, `frontend/app/contact/DemoForm.tsx`, `frontend/app/signup/page.tsx` y `frontend/app/booking/page.tsx`.
- **Clínica y recepción:** `frontend/app/admin/dashboard/page.tsx`, `frontend/app/admin/invoices/page.tsx`, `frontend/app/admin/support/page.tsx` y la agenda de `frontend/components/agenda/AgendaView.tsx` / `WeekCalendar.tsx`.
- **Profesional:** `frontend/app/doctor/patients/[id]/page.tsx` y `frontend/app/doctor/agenda/page.tsx`.
- **Paciente:** `frontend/app/portal/page.tsx` y `frontend/app/portal/home/page.tsx`.
- **Superadmin:** `frontend/app/superadmin/clinics/[id]/page.tsx` y `frontend/app/superadmin/support/page.tsx`.

Es una revisión de estructura y código, no una inspección visual ejecutada en navegador: no se tomaron capturas ni se pasó axe/Unslop sobre la aplicación. Por ello, las propuestas visuales se deben validar con una revisión de prototipo antes de rediseñar.

## Hallazgos priorizados

| Prioridad | Área | Evidencia y efecto | Propuesta |
|---|---|---|---|
| **P1** | Landmarks y navegación | `frontend/app/layout.tsx` envuelve todas las rutas en un elemento `<main>`; `SidebarLayout` crea otro `<main>` para el contenido autenticado. Además, el control que colapsa la barra lateral en `frontend/components/ui/layout.tsx` queda solo con icono cuando está contraída. Esto puede producir landmarks principales anidados y un botón sin nombre accesible. | Dejar un único landmark principal por página y dar nombre/estado explícito a los controles icon-only; comprobar navegación por teclado y lector de pantalla en desktop y móvil. |
| **P1** | Errores y recuperación | En `frontend/app/admin/support/page.tsx`, la carga y el envío de respuestas capturan errores con `console.error` sin mostrarlos al usuario. En `frontend/app/admin/dashboard/page.tsx`, `!stats.data` se presenta como falta de permisos incluso si falló la red. Una incidencia puede parecer una lista vacía o un rechazo de acceso. | Distinguir error de autorización, fallo de red y estado vacío; mostrar un mensaje en contexto y una acción para reintentar. |
| **P1** | Agenda accesible | En `frontend/components/agenda/AgendaView.tsx`, los botones anterior/siguiente muestran solo `IconChevronRight` y no tienen `aria-label`; su propósito no se anuncia. En `WeekCalendar.tsx`, el bloque de cita se apoya en una tarjeta densa de texto de `11px` y sus elementos de recordatorio/factura usan emojis. | Añadir nombres accesibles y estado seleccionado; mantener etiquetas visibles y sustituir emojis por iconos SVG de la familia compartida. Verificar contraste y zoom de las tarjetas de cita con datos largos. |
| **P2** | Tema oscuro | `DESIGN.md` pide que todas las pantallas se lean en ambos temas. La agenda conserva `bg-white`, `bg-brand-50` y bordes claros en `WeekCalendar.tsx`; algunos controles de búsqueda y agrupación de `AgendaView.tsx` tampoco tienen variantes `dark:`. En modo oscuro aparece un panel claro aislado dentro del shell oscuro. | Completar superficies, textos, bordes y foco del calendario y controles; validar una vista semanal y otra por profesional/gabinete en ambos temas. |
| **P2** | Landing y carácter propio | La portada tiene una identidad cromática coherente, pero combina un badge tipo eyebrow, una agenda ficticia dibujada con tarjetas, una cuadrícula de beneficios con iconos y tarjetas de precios. Son patrones SaaS comunes y podrían hacer que la plataforma parezca intercambiable pese a sus flujos clínicos reales. La agenda se marca correctamente como ilustrativa y ficticia. | Mantener el tono sobrio, pero destacar un flujo real del producto (con datos sintéticos y alcance veraz), una muestra por vertical prioritario y una sola acción visual principal. Evitar añadir otra cuadrícula de tarjetas por defecto. |
| **P2** | Jerarquía de facturación | `frontend/app/admin/invoices/page.tsx` coloca métricas, filtros por estado, pagador, búsqueda, lista y acciones de cobro en el mismo nivel de página. Para recepción, la acción frecuente de resolver pendientes compite con creación y consulta histórica. | Probar primero una jerarquía orientada a «pendientes y registrar cobro», dejando emisión y consulta histórica accesibles sin ocultarlas. Coordinar con la #134 antes de rediseñar este flujo. |
| **P2** | Sistema tipográfico | `frontend/tailwind.config.js` declara `Inter`, pero `frontend/app/layout.tsx` usa `font-sans` y comenta que utiliza fuentes de sistema para funcionar sin red. Sin una carga local de Inter, la familia efectiva depende del sistema operativo y puede variar entre estaciones clínicas. | Elegir explícitamente una fuente local y reproducible, o actualizar `DESIGN.md` y los tokens para documentar la pila de sistema que realmente se entrega. |
| **P2** | Componentes y formularios | Los componentes compartidos `Button`, `Input`, `Select`, `Card`, `Table` y `EmptyState` ofrecen una base consistente. Aun así, hay controles hechos a mano —por ejemplo el cálculo de precios de `frontend/app/page.tsx` y filtros de `AgendaView.tsx`— que pueden divergir en foco, etiquetas y estados. | Migrar primero los controles que afectan formularios y acciones frecuentes a componentes comunes; mantener excepciones solo cuando aporten una interacción distinta y accesible. |

## Fortalezas que conviene preservar

- La paleta azul/slate del producto tiene tokens centrales y no depende de gradientes llamativos.
- El shell autenticado, los botones, campos, tarjetas, estados y tabla ofrecen una base reutilizable; el foco visible global está definido en `frontend/app/globals.css`.
- La portada informa explícitamente que su agenda ilustrativa usa datos ficticios; conserva esa distinción en cualquier material comercial.
- Se identifican estados de carga y ausencia en varios flujos mediante `Spinner` y `EmptyState`; el trabajo debe completar errores y reintentos, no sustituir ese patrón.

## Secuencia de validación propuesta

1. Corregir landmarks, nombres accesibles y diferenciación entre error/permiso/vacío; son mejoras verificables sin cambiar la identidad visual.
2. Completar el tema oscuro y alinear controles locales con el sistema compartido.
3. Probar una dirección visual para la portada centrada en un flujo clínico auténtico y verticales prioritarios; validar primero con producto antes de implementarla.
4. Revisar la jerarquía de facturación junto con la #134 y comprobar agenda, ficha clínica, portal y alta a 1920×1080, además de tamaños compactos que sigan soportados.

**Siguiente decisión:** validar estas prioridades y la dirección para la portada antes de abrir un rediseño visual. No se aplicaron cambios de interfaz en esta issue.