# Tiempo de un mes con la receta de Jaqui y 8 meses, en la VM (07/12/2026)

**Qué se midió:** solo tiempo (no ganancia). Receta del modelo 4m (602 variables, R1, peso 2 a BAJA+2, undersampling
r = 0,1 por bagging) con los hiperparámetros de Jaqui (252 hojas, lr 0,0146, 1.054 árboles), train 201901–201908
(1.017.435 filas), 10 semillas (100–109), sin sombra. No se predijo ni se miró 201910.

**Máquina:** Google Cloud, plantilla de la cátedra `to-096ram-12vcpu` (e2-custom-12-98304, spot, 12 vCPU, 92 GB),
LightGBM 4.7.0 (igual que la PC). Guía: GoogleCloud_UBA2026.pdf, pág. 17–25.

**Cómo:** `preparar.py` (en la PC) arma el train y lo guarda como Dataset binario de LightGBM (191 MB zip);
`medir_vm.py` (en la VM, solo lightgbm) entrena las 10 semillas y anota cada una. Log: `log_vm.txt`.

## Resultado

| Parte | Tiempo |
|---|---|
| Armar variables (PC) | 17 s |
| Construir dataset (PC) | 9 s |
| Una semilla (VM) | 167–173 s, media **171 s** (muy estable) |
| 10 semillas (VM) | **28,5 min** |

Un mes completo en la VM ≈ fijo (~1 min: variables, dataset, predicción) + 2,85 min por semilla:
- 4 semillas ≈ 12,5 min (entra justo); 5 ≈ 15,3 min (no entra); 10 ≈ 29,5 min.
- No deja lugar para la segunda estrategia que pide la consigna (≥ 2 modelos por mes en 15 min).

Regla fijada antes: < ~12 min vale pensarlo; si con 2 semillas pasa de 15, se descarta. → Queda en el borde (4 semillas
≈ 12,5 min) y sin margen para otra estrategia.

## Decisión (KSZ, 07/12)

No conviene: la ventaja en ganancia de la ventana larga no se distingue del 4m (10 meses: +1,7 M/mes, 2 de 4, empate;
6 meses: −8,6 M) y ocuparía casi todo el tiempo. **Sigue el 4m.** Comparación de la misma medición en la PC: salteada
(no cambia la decisión). 10 meses en la VM: no medido (estimado ~3,6 min por semilla, entrarían 3).
