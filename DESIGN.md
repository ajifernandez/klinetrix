# Guía de estilos de la aplicación — Klinetrix

Esta guía define el lenguaje visual y los patrones de interacción de la interfaz de Klinetrix. Su objetivo es que las pantallas nuevas se sientan parte del mismo producto: una herramienta sanitaria profesional, tranquila, clara y fácil de usar durante el trabajo clínico.

## Identidad visual

- Prioriza claridad, confianza y lectura rápida. La interfaz debe ayudar a localizar información y completar tareas; evita adornos, animaciones o colores que compitan con los datos clínicos.
- Mantén una jerarquía visual sencilla: navegación y contexto, título de pantalla, contenido principal y acciones relacionadas.
- Reutiliza los tokens de `frontend/tailwind.config.js` y los componentes de `frontend/components/ui/`. No introduzcas paletas, tipografías ni estilos globales paralelos.

## Color y tema

Usa las clases semánticas de Tailwind (`brand-*`, `surface-*`, `success-*`, `warning-*`, `danger-*`) en vez de escribir valores hexadecimales en las vistas.

| Uso | Estilo del producto |
| --- | --- |
| Acción principal y selección activa | `brand-600` (`#2563eb`); hover en `brand-700` (`#1d4ed8`) |
| Fondo claro de página | `surface-50` (`#f8fafc`) |
| Tarjetas y encabezados claros | Blanco, con bordes `surface-200` (`#e2e8f0`) |
| Texto principal y secundario | `surface-900` (`#0f172a`) y `surface-500` (`#64748b`) |
| Navegación lateral | Fondo `surface-900` (`#0f172a`), texto claro y selección `brand-600` |
| Éxito, advertencia y error | Familias semánticas `success-*`, `warning-*` y `danger-*` |

- Conserva el tema claro como predeterminado en la primera visita. Respeta la elección guardada por el usuario (`telemed-theme`) y asegúrate de que cada pantalla y componente también se lea en modo oscuro.
- En modo oscuro, usa las superficies existentes: el fondo puede ser `surface-950` o `surface-900`, las tarjetas `surface-800`, y los bordes `surface-700`. Mantén contraste suficiente entre fondo, texto, borde y control.
- El color no debe ser la única señal de estado. Combínalo con texto, iconos o etiquetas comprensibles; no uses rojo o verde como decoración.

## Tipografía y contenido

- La familia de interfaz es Inter, con `system-ui` y fuentes del sistema como alternativas (`font-sans`).
- Usa una jerarquía sobria: títulos de pantalla normalmente `text-lg` y semibold; títulos de sección `text-base` y semibold; controles y texto de trabajo `text-sm`; ayudas y metadatos `text-xs` cuando sigan siendo legibles; cifras destacadas pueden usar `text-2xl`.
- Reserva el peso semibold para títulos y énfasis. Usa texto secundario para contexto y etiquetas, no para información clínica esencial.
- Escribe en español claro y directo. Presenta fechas y horas según `es-ES` y cantidades en EUR donde corresponda. Mantén unidades y estados explícitos.
- En vistas clínicas, prioriza nombres, fechas, alertas y acciones relevantes; evita párrafos densos y truncamientos que oculten información necesaria.

## Estructura y espaciado

- Las pantallas autenticadas usan `SidebarLayout`: navegación lateral oscura, encabezado con título y contexto, y un área principal desplazable. Mantén esta estructura en vez de recrear una cabecera o un menú local.
- La barra lateral admite modo compacto y navegación móvil tipo panel. En móvil, conserva el acceso al menú, el fondo de cierre y el espacio útil para el contenido.
- Sigue el espaciado existente: contenido principal con `p-4 sm:p-6`, tarjetas normalmente con `p-6`, controles con `px-3 py-2` y grupos con separación coherente (`gap-2`, `gap-4` o `gap-6`).
- Usa cuadrículas fluidas: una columna en pantallas estrechas y más columnas solo cuando la información pueda conservar una lectura cómoda. Las tablas deben poder desplazarse horizontalmente en móvil sin deformar las columnas.
- Usa radios moderados: `rounded-lg` en controles y botones, `rounded-xl` en tarjetas y paneles. Las sombras son discretas (`shadow-sm`) y sirven para separar capas, no para decorar.

## Componentes e interacción

- **Botones:** usa `Button` de `frontend/components/ui/components.tsx`. `primary` es para la acción principal; `secondary` para alternativas; `ghost` para acciones de baja prominencia; `danger` para acciones destructivas; `success` solo para confirmar un resultado positivo. Mantén una acción primaria dominante por sección o formulario.
- **Tarjetas:** usa `Card` para agrupar contenido relacionado, métricas o formularios. Mantén fondo, borde, radio y relleno coherentes; evita anidar tarjetas sin una separación funcional clara.
- **Campos:** usa `Input`, `Select` y `Textarea` con etiquetas visibles. Conserva el borde y foco azul, estados de error asociados al campo y mensajes de error legibles; no uses el placeholder como única etiqueta.
- **Estados y etiquetas:** reutiliza `Badge`, `StatusBadge`, `Alert` y el vocabulario de estados compartido. Un mismo estado debe tener el mismo color y texto en todas las pantallas.
- **Tablas:** utiliza los componentes `Table`, `Tr` y `Td` cuando encajen. Alinea números y cantidades a la derecha, deja claras las cabeceras y conserva separación de filas y estado hover sin depender de él para identificar acciones.
- **Carga y ausencia de datos:** muestra `Spinner` mientras una operación espera y `EmptyState` cuando no hay contenido, indicando qué ocurre y, si procede, el siguiente paso. No dejes áreas en blanco sin explicación.
- **Confirmaciones:** para acciones irreversibles o sensibles, explica qué se va a hacer y ofrece una opción clara para cancelar; usa los diálogos compartidos en lugar de introducir patrones visuales distintos.
- Los estados deshabilitado, cargando, error, éxito y solo lectura deben verse distintos y acompañarse de texto cuando sea necesario. Evita dobles envíos y deja claro cuándo se guardó un cambio.

## Accesibilidad y adaptación

- Mantén controles semánticos, etiquetas asociadas y nombres accesibles para botones con solo un icono. Todo flujo debe poder completarse con teclado.
- Conserva el indicador global de foco visible de `frontend/app/globals.css`; no elimines el outline ni lo sustituyas por un estado imperceptible. El foco debe distinguirse también en modo oscuro.
- Comunica errores junto al campo correspondiente y con texto; asocia el mensaje al control y marca el estado inválido. Mantén mensajes y objetivos táctiles utilizables en móvil.
- Comprueba contraste, zoom y desbordamiento en ambos temas y en móvil/escritorio. No resuelvas problemas de espacio reduciendo texto esencial o escondiendo acciones importantes.
- Respeta `prefers-reduced-motion` cuando añadas movimiento; usa transiciones cortas para cambios de estado y evita animaciones persistentes.

## Referencias de implementación

- [Tokens de color, tipografía y radios](frontend/tailwind.config.js)
- [Estilos globales y foco visible](frontend/app/globals.css)
- [Componentes compartidos](frontend/components/ui/components.tsx)
- [Estructura de navegación autenticada](frontend/components/ui/layout.tsx)
- [Persistencia del tema](frontend/lib/useTheme.tsx)