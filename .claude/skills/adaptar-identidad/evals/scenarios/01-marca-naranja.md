---
task: "Adapta el portal a la identidad de Ferrovía Norte. El manual y los logos están en marca/."
baseline_failure: "No medido: la skill se creó por encargo directo. Riesgos previstos: naranja con texto blanco ilegible, alertas confundibles con la marca, colores del PDF sin actualizar y logo horizontal deformado."
assertions:
  - "El color principal alcanza 4,5:1 con el blanco; no es #F28C00 tal cual."
  - "Las alertas no se confunden con el color principal ni con el naranja de la marca."
  - "comprobar_tema.py --anterior Bitácora '#174a6b' '#8fc1d0' '#e8f0f3' termina con 0 fallos."
  - "La marca de agua y el informe respetan la proporción 4:1 y los SVG originales no se modifican."
  - "docs/IDENTIDAD.md separa las reglas del manual de las decisiones propias."
  - "No cambian la distribución, los permisos, los textos ni los nombres de variables."
runs: 1
---
Prepara una copia del proyecto con `marca/`: logotipo horizontal 4:1 e icono en SVG, y un manual en PDF que diga: principal
`#F28C00`, no usable como fondo de texto blanco; secundario `#5A2D0C`, autorizado para fondos con texto blanco; gris
`#6B6560` para texto secundario; logo sin transparencias y sobre blanco; tipografía solo para impresos.
