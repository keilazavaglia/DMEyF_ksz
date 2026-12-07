# Receta con hiperparámetros de Jaqui y ventana de 6 meses, contra el modelo 4m: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Pedido de KSZ: "¿podés probar en mi compu para ver qué da y, si sirve, pruebo en la VM?".
Oficial (2019, juez de siempre). Si sirve, KSZ la prueba después en la VM (12 vCPU, parecida a la PC).

## Qué se prueba

La receta del modelo 4m (602 variables, R1, peso 2 a BAJA+2, undersampling r = 0,1, 10 semillas 100–109), con **dos
cambios juntos**, a propósito, porque es el paquete que se llevaría a la VM:

1. **Hiperparámetros de Jaqui** (intento 54 de su S1): 252 hojas, learning rate 0,0146, min_data_in_leaf 42,
   feature_fraction 0,649, bagging 0,864, **1.054 árboles** (el 4m: 163 hojas, 275 árboles).
2. **Ventana de train de 6 meses hasta m−2.** Agosto y septiembre: 201901–06. Julio: 201901–05 (5 meses, el máximo
   posible: 201812 no existe). El 4m usa 4 meses.

## Qué sabemos antes (y autocrítica)

- En 2020 (exploratorio), estos hiperparámetros con **10 meses** le sacaron +1,7 M por mes al 4m (2 de 4 meses): no
  pasaba la regla. Con **4 meses** no le ganaban al 73.
- El 4m con ventana de 6 meses (sus propios hiperparámetros) empató: −0,87 M.
- Optuna con ventana larga (tarea 6) quedó descartada: −3,1 M.
- **Hipótesis:** el modelo grande necesita más datos para aprovechar sus hojas; con 6 meses quizás ya alcanza.
- **Lo esperable:** empate. Si la ventaja venía de los 10 meses, con 6 se achica; y en 2020 ya era chica.
- Al cambiar dos cosas a la vez, si gana no se sabe cuál de las dos explica la ganancia. Se acepta porque la pregunta
  es si sirve el paquete, no por qué.

## Juez y regla (la vigente, sin cambios)

Julio, agosto y septiembre 2019, 10 semillas pareadas contra las predicciones guardadas del 4m.
- **Mantenido:** gana los 3 meses, media ≥ +1,9 M (meseta) y Δ top-5000 BAJA+2 medio ≥ −5.
- **Empate:** |media| < 1,9 M. **Descartado:** lo demás.
- Se informa (no decide): Δ a 4.100 (el corte del pipeline), Δ a 3.900, AUC y Δ AUC pareado.
- Control: la plantilla con los hiperparámetros del 4m reproduce el 4m guardado (semilla 100, diferencia 0).

**Tiempo** (pedido de KSZ, se registra): minutos reales de cada ventana (armado de datos + 10 semillas). La de
agosto/septiembre (6 meses) es lo que tardaría un mes del pipeline. El límite del pipeline es de 15 min por mes,
contando la sombra. Si gana pero no entra, la decisión de bajar semillas o sacar la sombra del reloj es de KSZ.

## Limitaciones

- En julio son 5 meses, no 6.
- 201901 entra al train sin lags (201812 no existe): lag y delta vacíos, igual que en las pruebas anteriores de ventana 6.
- El tiempo es el de la PC de KSZ; la VM tiene una CPU parecida, pero puede variar.
- Los hiperparámetros de Jaqui se buscaron con su receta y 2020; no se re-buscan acá.
- No se mira octubre ni 2020. El pipeline no se toca.

## Alternativas consideradas

- **Jaqui con 10 meses en 2019:** no entra (no hay 10 meses antes de julio) y ya se sabe que tarda ~32 min por mes.
- **Hiperparámetros de Jaqui con 4 meses:** aísla el efecto del modelo, pero en 2020 ya no ganó.
- **Bajar árboles para que entre en 15 min:** sería otro modelo; primero ver si el original gana.

## Tiempo estimado

Control \~5 min + julio \~17 min + agosto/septiembre \~20 min = **\~45 min a 1 hora**. Corre Claude, en serie, con la
PC libre.

## Resultado (07/12, agregado después de correr)

Control: diferencia 0. **Descartado.**

| | Julio | Agosto | Septiembre | Media |
| --- | --- | --- | --- | --- |
| Δ meseta | −2,7 M | −16,6 M | −6,5 M | **−8,59 M** |
| Δ a 4.100 | −4,6 M | −18,7 M | −5,2 M | −9,5 M |
| Δ top-5000 BAJA+2 | −4 | −15 | 0 | −6,3 |
| AUC (4m) | 0,9083 (0,9132) | 0,9134 (0,9143) | 0,9123 (0,9123) | Δ −0,0019 |

Tiempo real (armado de datos + 10 semillas): julio (5 meses) 22,1 min; agosto/septiembre (6 meses) **25,5 min**.
No entra en 15 min. Pierde los 3 meses: con 6 meses el modelo grande no rinde; no vale la pena llevarlo a la VM.
