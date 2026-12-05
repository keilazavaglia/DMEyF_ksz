# Re-chequeos con el modelo 4m: resultado (05/12/2026)

Plan y regla: `plan.md` (commits `330b808` y `8964a5c`, antes de mirar resultados). Números: `resultado.json`
(contra el modelo 4m; `resultado_contra_73_invalido.json` es de la primera corrida con el error de referencia
y no se usa). Log: `log.txt` (segunda corrida, que reusó las predicciones guardadas de peso1).

**Control:** el modelo 4m corrido con este script, semilla 100 = la semilla 100 guardada (diferencia 0).

## Resultado (cada variante contra el modelo 4m; juez jul/ago/sep 2019, 10 semillas pareadas)

| Variante | Δ meseta jul / ago / sep | Media | Δ a 3.900 (media) | Δ máx. curva (media) | Δ AUC jul / ago / sep (2 desvíos entre semillas) | Resultado |
|---|---|---|---|---|---|---|
| peso 1 (en vez de 2) | −0,1 / −2,5 / +0,6 | −0,63 M | +3,67 M | −0,91 M | +0,0002 / −0,0013 / +0,0003 (0,0024 / 0,0027 / 0,0015) | **empate** |
| ventana 6 (julio 5) | +1,4 / −3,2 / −0,8 | −0,87 M | +0,37 M | −1,13 M | +0,0001 / +0,0018 / +0,0022 (0,0028 / 0,0033 / 0,0017) | **empate** |
| lag 3 | +1,1 / −2,4 / −1,7 | −0,99 M | −1,10 M | −2,60 M | −0,0000 / −0,0006 / +0,0004 | **empate** |
| tendencia 4 meses | −3,5 / −2,1 / +0,4 | −1,72 M | +0,37 M | −2,81 M | −0,0001 / +0,0014 / +0,0025 (0,0033 / 0,0038 / 0,0029) | **empate** |
| deltas de todas | +0,1 / −3,8 / −1,0 | −1,57 M | +1,10 M | −2,01 M | +0,0008 / −0,0005 / +0,0002 | **empate** |

Ninguna queda **DUDOSA**: ningún Δ AUC supera 2 desvíos entre semillas en los 3 meses. Ventana 6 y tendencia
suben el AUC en agosto y septiembre (en septiembre, ventana 6 supera los 2 desvíos), pero no en julio.

## Lectura

- **Con hiperparámetros buscados con 4 meses, las 5 decisiones dan lo mismo que con el 73:** peso 2, ventana
  4, sin lag 3, sin tendencia y deltas solo relativos de montos siguen siendo, como mínimo, tan buenas como la
  alternativa. Ninguna alternativa gana. **Las pruebas anteriores siguen valiendo** con el modelo nuevo.
- **Ventana 6:** empata (−0,87 M), con AUC algo mejor en agosto y septiembre. Con este modelo, más meses no
  pagan en ganancia. Era una de las dos condiciones para la búsqueda larga (tarea 6); la otra es 3b
  (hiperparámetros de Jaqui con 10 meses), que se volvió a correr después de un arreglo.
- **Peso 1:** empate en meseta (−0,63 M) pero +3,7 M a 3.900. Signos mezclados entre la meseta y el corte fijo:
  no alcanza para cambiar. Si se quisiera mirar, es la candidata a re-chequear con el corte fijo como criterio.

## Decisión

Ninguna variante se adopta. La receta del modelo 4m queda como está.
