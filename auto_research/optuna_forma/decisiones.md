# Optuna chico desde el 73 (objetivo interno): resultado (03/12/2026)

Plan: `plan.md` (commit 77a11ca, antes de correr). KSZ eligió el objetivo "interno". Números: `log_buscar.txt`,
`interno/mejor.json`, `interno/resultado.json`, `log_confirmar.txt`.

## Búsqueda (train 201903–04, valida 201906, 1 semilla, 30 intentos)
- Intento 0 = el 73: 242,7 M (mejor corte 600 árboles; a 400, 239,8 M).
- Mejor: intento 4, **max_depth 16, num_leaves 113, min_data_in_leaf 64, 500 árboles: 254,1 M** (+11,4 M en junio).
- 25 de los 29 intentos nuevos le ganan al 73 en junio. Zona repetida: max_depth 11–12, 35–60 hojas,
  min_data 50–130, 600–1.100 árboles (≈ 249–251 M).

## Juez (10 semillas 100–109, contra el 73 con las mismas semillas)
| Δ contra el 73 | Julio | Agosto | Sept | **Media** |
|---|---|---|---|---|
| Ganancia meseta | −1,77 M | −1,00 M | −0,07 M | **−0,95 M** |
| Corte 3.900 | −4,4 M | +5,5 M | +1,1 M | +0,7 M |
| Top5k | −2 | +3 | +2 | +1,0 |
AUC: −0,0016 en julio, −0,0014 en agosto, igual en septiembre.

**Resultado: empate** (media dentro de ±1,9 M), pero pierde en meseta en los tres meses. El 73 queda como está.

## Lectura
- La ventaja de junio (+11,4 M) **no se trasladó** a julio–septiembre: fue en buena parte selección sobre ruido
  (1 semilla, 30 intentos) y/o algo propio de junio. Es el patrón "lo que sube el mes de búsqueda no siempre sube
  el siguiente" que vio también el otro grupo.
- Que casi todos los intentos le ganen al 73 en junio sugiere que el criterio interno con 1 semilla no distingue
  bien entre configuraciones de este nivel.
- Junto con max_depth (10 y 14) y bagging de las bajas: tres pruebas sobre la forma y el muestreo de los árboles,
  ninguna mejora al 73. Los hiperparámetros del 73 parecen estar en una meseta.
- Posible siguiente (no corrido, no fijado): probar la "zona" repetida (max_depth 12, ~40 hojas, ~1.000 árboles)
  en vez del mejor intento suelto. Ojo: elegirla mirando esta búsqueda también es selección.
- Octubre no se miró. Nada cambia en el pipeline.
